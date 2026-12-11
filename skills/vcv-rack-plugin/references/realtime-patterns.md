# Engine-thread patterns

`Module::process()` runs on the engine thread, once per sample per module, with a deadline shared by the whole
patch. It must not allocate or free memory, lock a mutex, wait on anything, do file or network I/O, join a thread,
or destroy a heavy object. Everything else in a module runs elsewhere:

| Code | Thread | Notes |
|---|---|---|
| Constructor, destructor | UI thread | Rack deletes a module on the UI thread after removing it from the engine |
| `process()` | engine | |
| `dataFromJson()` | UI thread | On patch load before the module joins the engine; on preset load with the engine locked, so slow work there stalls audio |
| `onReset()`, `onRandomize()` | UI thread, engine locked | Same: keep them fast |
| `onAdd()`, `onRemove()` | UI thread, engine locked | Patch-storage files are read in `onAdd()` |
| `onSave()` | UI thread | Write patch-storage files here |
| `onExpanderChange()` | Engine thread at the start of a block, or UI thread with the engine locked | See [expander messages](#expander-messages); never during `process()` |
| Widget `step()`, `draw()`, menus | UI thread | Shares state with `process()` without a lock: see below |

Two threads reading and writing the same plain `float`, `int` or array without synchronization is a data race,
undefined behaviour in C++, even where a torn value would look harmless: the compiler may cache, split or reorder
the accesses. Share a single value as a `std::atomic` with explicit `load()` and `store()` (a mode, a gain, a
flag); hand an array to the UI as whole snapshots ([below](#values-for-the-ui)); hand heavy objects over with the
loader. Menu actions run on the UI thread without the engine lock, so they may write only atomics and state the
engine never reads; `onReset()`, `onRandomize()` and preset loads run with the engine locked.

The code in this file was built against SDK 2.6.6 and ran in tests linking `libRack`: a stress test of 401 load
requests (some failing, some superseded) ended with monotonic generations, the last request adopted, no object
leaked and none destroyed on the simulated engine thread. The loader and the snapshot buffer also ran under
ThreadSanitizer in a Rack-free test, with no report, while a deliberate plain-float race in the same test is
reported. The expander test reproduces the engine's frame order and buffer flip.

## Loading files without blocking the engine

Ownership contract: every loaded object has exactly one owner at any moment. The engine touches only atomics; the
UI thread and the worker share a mutex for the requested path, which the engine never takes.

1. **Request** (UI thread, `dataFromJson()`, menu actions): under the mutex, store the path and bump a generation;
   wake the worker.
2. **Load** (worker thread): read and decode outside any lock; tag the result with the generation it serves.
3. **Publish** (worker): a result whose generation is no longer wanted is destroyed by the worker. Otherwise it
   goes into `pending`, replacing (and destroying) any result the engine has not adopted yet.
4. **Adopt** (engine): with atomics only, take `pending`; if it is still wanted, it becomes `active` and the old
   `active` moves to `retired`; if a newer request arrived meanwhile, the fresh object itself is retired.
5. **Retire** (worker): destroys whatever is in `retired`, outside the mutex, so a request never waits for a
   destructor. The engine waits to adopt again until the slot is empty, so it never overwrites a retiree and never
   frees anything.
6. **Shutdown** (destructor, UI thread): stop and join the worker, then free `pending`, `retired` and `active`.
   Joining waits for a load in progress, so the UI may pause for one load; the engine never waits.

A failed load (`load()` returns nullptr) records its generation: `failed()` is true until the next request. The
previous object stays with the loader, and the module decides whether it may still be used: `adopt()` returns the
newest object adopted, and `wantedGeneration()` says which request is current. The sampler below plays only the
current request's sample, so it is silent while a new one loads and after a failure; a module that swaps impulse
responses or models may prefer to keep the old one until the new one is ready.

<!-- harness: sampler/src/AsyncLoader.hpp -->
```cpp
#pragma once
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <mutex>
#include <string>
#include <thread>

/** Loads heavy, immutable objects (samples, models, IRs) off the engine thread.

Every T* has exactly one owner at any moment:
- the worker builds T and publishes it in `pending`; it destroys what it takes back out and everything in `retired`,
  outside its mutex, so request() never waits for a destructor;
- the engine thread calls adopt(): it moves pending -> active and active -> retired with atomics only;
- the destructor (UI thread, after Rack removed the module from the engine) stops the worker and frees the rest.

Each request gets the next generation number. adopt() keeps returning the previous object until the new one is
ready, and never adopts a superseded one; the caller decides whether an older generation may still be used.

T provides `static T* load(const std::string& path)` (nullptr on failure) and a `uint32_t generation` member.
*/
template <typename T>
struct AsyncLoader {
	AsyncLoader() {
		worker = std::thread(&AsyncLoader::run, this);
	}

	~AsyncLoader() {
		{
			std::lock_guard<std::mutex> lock(mutex);
			stopping = true;
		}
		wake.notify_one();
		worker.join();
		delete pending.exchange(nullptr);
		delete retired.exchange(nullptr);
		delete active;
	}

	/** Any thread except the engine: menu actions, file drops, dataFromJson(). */
	void request(const std::string& path) {
		std::lock_guard<std::mutex> lock(mutex);
		requestedPath = path;
		wanted.fetch_add(1, std::memory_order_acq_rel);
		hasRequest = true;
		wake.notify_one();
	}

	/** Any thread. The generation of the latest request: adopt() returns an object of it once it is loaded. */
	uint32_t wantedGeneration() const {
		return wanted.load(std::memory_order_acquire);
	}

	/** Any thread. True when the latest request could not be loaded. */
	bool failed() const {
		uint32_t w = wanted.load(std::memory_order_acquire);
		return w != 0 && failedGeneration.load(std::memory_order_acquire) == w;
	}

	/** Engine thread only. No lock, wait, allocation or destruction. Returns the current object or nullptr. */
	const T* adopt() {
		// Hold the swap until the worker has collected the previous retiree: one slot, never overwritten.
		if (retired.load(std::memory_order_acquire) == nullptr) {
			T* fresh = pending.exchange(nullptr, std::memory_order_acq_rel);
			if (fresh) {
				if (fresh->generation == wanted.load(std::memory_order_acquire)) {
					retired.store(active, std::memory_order_release);
					active = fresh;
				}
				else {
					// Superseded by a newer request while it waited: the worker destroys it.
					retired.store(fresh, std::memory_order_release);
				}
			}
		}
		return active;
	}

private:
	std::mutex mutex;
	std::condition_variable wake;
	std::string requestedPath;
	bool hasRequest = false;
	bool stopping = false;
	std::atomic<uint32_t> wanted{0};
	std::atomic<uint32_t> failedGeneration{0};
	std::atomic<T*> pending{nullptr};
	std::atomic<T*> retired{nullptr};
	T* active = nullptr;
	std::thread worker;

	void run() {
		std::unique_lock<std::mutex> lock(mutex);
		while (!stopping) {
			wake.wait_for(lock, std::chrono::milliseconds(20), [this] { return stopping || hasRequest; });
			bool load = hasRequest && !stopping;
			hasRequest = false;
			std::string path = load ? requestedPath : std::string();
			uint32_t generation = wanted.load();
			lock.unlock();

			// Destroy what the engine retired: here, not on the engine thread, and not under the mutex.
			delete retired.exchange(nullptr, std::memory_order_acq_rel);
			if (load) {
				T* fresh = T::load(path);
				if (!fresh)
					failedGeneration.store(generation, std::memory_order_release);
				else {
					fresh->generation = generation;
					if (generation != wanted.load(std::memory_order_acquire))
						delete fresh;  // stale: a newer request arrived while loading
					else
						delete pending.exchange(fresh, std::memory_order_acq_rel);  // replaces a result never adopted
				}
			}
			lock.lock();
		}
	}
};
```

Using it from a module (the full module, with its JSON state, is in [module-template.md](module-template.md)):

<!-- harness: sampler/src/Sampler.hpp#sampledata -->
```cpp
/** Immutable once published: the engine only reads it. */
struct SampleData {
	uint32_t generation = 0;
	float sampleRate = 48000.f;
	std::vector<float> frames;

	/** Runs on the loader's worker thread; nullptr when the file cannot be read. An empty path gives an empty
	sample (a clear). To need no decoder, this example reads raw 32-bit float mono files at 48 kHz; a real loader
	decodes WAV or FLAC here and takes the file's own sample rate. */
	static SampleData* load(const std::string& path) {
		SampleData* s = new SampleData;
		if (path.empty())
			return s;
		if (FILE* f = std::fopen(path.c_str(), "rb")) {
			float buffer[1024];
			size_t n;
			while ((n = std::fread(buffer, sizeof(float), 1024, f)) > 0)
				s->frames.insert(s->frames.end(), buffer, buffer + n);
			std::fclose(f);
		}
		if (s->frames.empty()) {
			delete s;
			return nullptr;
		}
		return s;
	}
};
```

The module holds `AsyncLoader<SampleData> loader;`, calls `loader.request(path)` from `dataFromJson()`,
`onReset()` or a menu action, and starts `process()` with `loader.adopt()`, playing the result only if its
`generation` equals `loader.wantedGeneration()`. When the generation it plays changes, it resets its playback
state, so nothing carries over from one sample to the next.

Variants that keep the same contract: a fixed ring of request slots where only the newest survives (see
TriggerFish in [examples.md](examples.md)); a lock-free queue of retired objects instead of one slot.

## Values for the UI

A single value the UI shows or sets (a mode, a level for a meter) is a `std::atomic`: the writer calls `store()`,
the reader `load()`. A menu wires such a value through getter and setter callbacks:

<!-- harness: sampler/src/Sampler.cpp#mode-menu -->
```cpp
menu->addChild(createIndexSubmenuItem("Mode", {"One-shot", "Loop"},
	[=] { return (size_t) module->mode.load(); },
	[=](size_t mode) { module->mode.store((int) mode); }));
```

An array (a scope trace, a spectrum) goes to the UI whole, through three buffers with one owner each. The engine
fills its buffer and publishes it; the UI takes the newest complete one and never sees a buffer being written:

<!-- harness: src/SnapshotBuffer.hpp -->
```cpp
#pragma once
#include <atomic>
#include <cstdint>

/** Hands whole frames of N floats from the engine thread to the UI thread, without locks and without mixed frames.

Three buffers; each has exactly one owner at any moment:
- the engine owns the one it fills; publish() swaps it into the shared slot and takes back the slot's previous one;
- the UI owns the one it draws; latest() swaps it into the shared slot when a newer frame is waiting there;
- the shared slot holds the newest complete frame, or the one the UI gave back.
Neither side ever touches a buffer the other owns, and neither waits. Frames published between two reads are
skipped: the UI always gets the newest complete one. One engine thread and one UI thread only. */
template <int N>
struct SnapshotBuffer {
	/** Engine thread: the frame being filled. */
	float* writeBuffer() {
		return buffers[write];
	}

	/** Engine thread: the filled frame becomes the newest; writeBuffer() is now a different buffer. */
	void publish() {
		write = shared.exchange(write | FRESH, std::memory_order_acq_rel) & INDEX;
	}

	/** UI thread: the newest complete frame (zeros before the first publish), valid until the next call. */
	const float* latest() {
		if (shared.load(std::memory_order_acquire) & FRESH)
			read = shared.exchange(read, std::memory_order_acq_rel) & INDEX;
		return buffers[read];
	}

private:
	enum : uint8_t { INDEX = 3, FRESH = 4 };
	float buffers[3][N] = {};
	std::atomic<uint8_t> shared{1};
	uint8_t write = 0;  // engine thread only
	uint8_t read = 2;   // UI thread only
};
```

Atomics per value would avoid the data race too, but a reader could then draw a trace that mixes two frames; use
them only where that is acceptable. The display that draws from this buffer is in
[panel-design.md](panel-design.md#custom-displays).

## Expander messages

Neighbouring modules exchange data through double buffers that the **receiver** owns. The sender writes the
receiver's `producerMessage` and requests a flip; after every module has processed the frame, the engine swaps
`producerMessage` and `consumerMessage` of each expander that requested it. The receiver reads
`consumerMessage`, so delivery is **one sample late**, in both directions.

<!-- harness: src/Expander.hpp -->
```cpp
#pragma once
#include "plugin.hpp"

/** What HostExpander (on the right) sends to Host (on the left). Host, the receiver, owns both buffers. */
struct HostMessage {
	float level = 1.f;
	int64_t frame = -1;     // args.frame when it was written
	int64_t senderId = -1;  // Module::id of the module that wrote it
};

struct Host : Module {
	enum ParamId { PARAMS_LEN };
	enum InputId { AUDIO_INPUT, INPUTS_LEN };
	enum OutputId { AUDIO_OUTPUT, OUTPUTS_LEN };
	enum LightId { LIGHTS_LEN };

	float lastLevel = 1.f;

	Host() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		configInput(AUDIO_INPUT, "Audio");
		configOutput(AUDIO_OUTPUT, "Audio");
		// The receiver allocates its double buffer: senders write producerMessage, the engine swaps the two.
		rightExpander.producerMessage = new HostMessage;
		rightExpander.consumerMessage = new HostMessage;
	}

	~Host() {
		delete static_cast<HostMessage*>(rightExpander.producerMessage);
		delete static_cast<HostMessage*>(rightExpander.consumerMessage);
	}

	void process(const ProcessArgs& args) override {
		float level = 1.f;  // neutral: no expander, or no fresh message from it
		Module* sender = rightExpander.module;
		// Look at the buffer only while the right neighbour is the expected model.
		if (sender && sender->model == modelHostExpander) {
			const HostMessage* msg = static_cast<const HostMessage*>(rightExpander.consumerMessage);
			// Use only what this neighbour wrote in the previous frame. The buffer keeps its last message when the
			// sender is bypassed, moved away or replaced, so an old message, or one from another module, is ignored.
			if (msg->frame == args.frame - 1 && msg->senderId == sender->id)
				level = msg->level;
		}
		lastLevel = level;
		outputs[AUDIO_OUTPUT].setVoltage(level * inputs[AUDIO_INPUT].getVoltage());
	}
};

struct HostExpander : Module {
	enum ParamId { LEVEL_PARAM, PARAMS_LEN };
	enum InputId { INPUTS_LEN };
	enum OutputId { OUTPUTS_LEN };
	enum LightId { CONNECTED_LIGHT, LIGHTS_LEN };

	HostExpander() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		configParam(LEVEL_PARAM, 0.f, 1.f, 1.f, "Level", "%", 0.f, 100.f);
	}

	void process(const ProcessArgs& args) override {
		Module* host = leftExpander.module;
		bool connected = host && host->model == modelHost;
		if (connected) {
			HostMessage* msg = static_cast<HostMessage*>(host->rightExpander.producerMessage);
			msg->level = params[LEVEL_PARAM].getValue();
			msg->frame = args.frame;
			msg->senderId = id;
			// The engine swaps Host's buffers after this frame; Host reads the message one sample later.
			host->rightExpander.requestMessageFlip();
		}
		lights[CONNECTED_LIGHT].setBrightness(connected ? 1.f : 0.f);
	}
};
```

Rules:

- Allocate both buffers in the receiver's constructor and free them in its destructor; never in `process()`.
- Before touching a neighbour's buffers, check the neighbour's `model`; a different module may sit there, or none.
- Read only `consumerMessage`, write only the neighbour's `producerMessage`, and copy plain data (no pointers into
  the other module, which can be deleted at any time).
- A buffer keeps its last message when the sender stops writing: when it is bypassed (Rack then calls
  `processBypass()` instead of `process()`), moved away, or replaced between blocks by another module of the same
  model. Stamp each message with `args.frame` and the sender's `id`, and use it only when it was written in the
  previous frame by the current neighbour; otherwise use the neutral value. This keeps the one-frame delivery.
- `onExpanderChange(const ExpanderChangeEvent& e)` (`e.side`: 0 left, 1 right) fires when a neighbour pointer
  changes, from `Module::setExpanderModule()`. At SDK 2.6.6 that happens in two places: `Engine::stepBlock()`, on
  the engine thread at the start of a block, links the modules now placed beside this one; and
  `Engine::removeModule()` (also used to clear a patch), on the UI thread with the engine exclusively locked,
  unlinks the removed module from its neighbours and its neighbours from it, synchronously. Neither runs during
  `process()`: reset engine-side state there; do not allocate, wait or touch the UI.
- Checked in a simulated engine (each module's `process()`, or nothing when bypassed, then the flips, as
  `Engine_stepFrame()` does): the host reads the expander's value one frame later; after a same-model
  replacement, a disconnect and reconnect, and a bypass, it uses the neutral level until a fresh message from the
  current neighbour arrives, and the bypassed sender's last message still arrives once; a neighbour of the wrong
  model is ignored. Without the frame and sender checks, five of these checks fail.

## Polyphony

Rack carries up to 16 channels per cable (`PORT_MAX_CHANNELS`).

- **The module owns the voice count.** Choose a primary input (usually pitch or audio):
  `int channels = std::max(1, inputs[PRIMARY].getChannels());` Some modules take the maximum over several inputs
  instead. Unpatched means one voice.
- **Secondary inputs** use `getPolyVoltage(c)`: a mono cable returns channel 0 for every voice (broadcast); a poly
  cable with fewer channels gives 0 V to the missing ones: channels never written are 0, and when a cable's count
  drops, the engine zeroes the input's channels from the new count up to the old one. Use
  `getNormalPolyVoltage(normal, c)` for inputs with a default when unpatched.
- **Outputs**: call `outputs[OUT].setChannels(channels)` every frame. On a connected output it zeroes the channels
  from the new count up to the old one; on an unconnected output it does nothing. `setChannels(0)` means 1.
  Only channels below the count reach the cable: a SIMD write past the count stays in the port.
- **Changing counts**: voices that become active should start clean (reset their state), not resume whatever they
  held when they were last used. See `activeChannels` in the oscillator in [dsp-patterns.md](dsp-patterns.md).
- **Monophonic modules** sum polyphonic audio with `getVoltageSum()` and read CV with `getVoltage()` (channel 0).
  Tag modules that handle polyphony `Polyphonic` in `plugin.json`.
- Checked with the oscillator: one voice when unpatched, four voices from a four-channel pitch cable, a mono FM
  cable reaching all voices, a two-channel FM cable leaving the other voices unmodulated, the output shrinking with
  the input, and returning voices starting from phase 0.

Disconnected ports have 0 channels and `isConnected()` false. In tests without the engine, simulate a cable by
setting `port.channels` directly, as the engine does; see [testing.md](testing.md).
