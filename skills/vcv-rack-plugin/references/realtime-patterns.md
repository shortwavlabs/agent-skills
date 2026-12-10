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
| `onExpanderChange()` | engine, at the start of a block | |
| Widget `step()`, `draw()`, menus | UI thread | Reads engine state without locks: keep shared values to plain floats and ints, or publish them as below |

The code in this file was built against SDK 2.6.6 and ran in tests linking `libRack`: a stress test of 401 load
requests (some failing, some superseded) ended with monotonic generations, the last request adopted, no object
leaked and none destroyed on the simulated engine thread; the expander test reproduces the engine's buffer flip.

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
5. **Retire** (worker): destroys whatever is in `retired`. The engine waits to adopt again until the slot is empty,
   so it never overwrites a retiree and never frees anything.
6. **Shutdown** (destructor, UI thread): stop and join the worker, then free `pending`, `retired` and `active`.
   Joining waits for a load in progress, so the UI may pause for one load; the engine never waits.

A failed load (`load()` returns nullptr) leaves the current object in place.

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
- the worker builds T and publishes it in `pending`; it destroys what it takes back out and everything in `retired`;
- the engine thread calls adopt(): it moves pending -> active and active -> retired with atomics only;
- the destructor (UI thread, after Rack removed the module from the engine) stops the worker and frees the rest.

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
		wanted.store(wanted.load() + 1);
		hasRequest = true;
		wake.notify_one();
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
	std::atomic<T*> pending{nullptr};
	std::atomic<T*> retired{nullptr};
	T* active = nullptr;
	std::thread worker;

	void run() {
		std::unique_lock<std::mutex> lock(mutex);
		while (!stopping) {
			wake.wait_for(lock, std::chrono::milliseconds(20), [this] { return stopping || hasRequest; });
			// Destroy what the engine retired, here and not on the engine thread.
			delete retired.exchange(nullptr, std::memory_order_acq_rel);
			if (stopping || !hasRequest)
				continue;
			hasRequest = false;
			std::string path = requestedPath;
			uint32_t generation = wanted.load();
			lock.unlock();

			T* fresh = T::load(path);
			if (fresh) {
				fresh->generation = generation;
				if (generation != wanted.load(std::memory_order_acquire))
					delete fresh;  // stale: a newer request arrived while loading
				else
					delete pending.exchange(fresh, std::memory_order_acq_rel);  // replaces a result never adopted
			}
			lock.lock();
		}
	}
};
```

Using it from a module (the full module, with its JSON state, is in [module-template.md](module-template.md)):

```cpp
/** Immutable once published: the engine only reads it. */
struct SampleData {
	uint32_t generation = 0;
	float sampleRate = 48000.f;
	std::vector<float> frames;

	/** Runs on the loader's worker thread. A real loader would decode the file here. */
	static SampleData* load(const std::string& path) {
		SampleData* s = new SampleData;
		if (!path.empty())
			s->frames.assign(4800, 0.f);
		return s;
	}
};
```

The module holds `AsyncLoader<SampleData> loader;`, calls `loader.request(path)` from `dataFromJson()`,
`onReset()` or a menu action, and starts `process()` with `const SampleData* sample = loader.adopt();`.

Variants that keep the same contract: a fixed ring of request slots where only the newest survives (see
TriggerFish in [examples.md](examples.md)); a lock-free queue of retired objects instead of one slot.

## Expander messages

Neighbouring modules exchange data through double buffers that the **receiver** owns. The sender writes the
receiver's `producerMessage` and requests a flip; after every module has processed the frame, the engine swaps
`producerMessage` and `consumerMessage` of each expander that requested it. The receiver reads
`consumerMessage`, so delivery is **one sample late**, in both directions.

```cpp
#pragma once
#include "plugin.hpp"

/** What HostExpander (on the right) sends to Host (on the left). Host, the receiver, owns both buffers. */
struct HostMessage {
	float level = 1.f;
	int64_t frame = -1;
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
		float level = 1.f;
		// Trust the buffer only while the right neighbour is the expected model.
		if (rightExpander.module && rightExpander.module->model == modelHostExpander) {
			const HostMessage* msg = static_cast<const HostMessage*>(rightExpander.consumerMessage);
			// Written during the previous engine frame, so msg->frame == args.frame - 1.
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
- `onExpanderChange(const ExpanderChangeEvent& e)` (`e.side`: 0 left, 1 right) fires on the engine thread, at the
  start of the next block after a neighbour changes; use it to reset state, not to allocate.
- Checked: in a simulated engine frame (process both modules, then flip), the host reads the expander's value one
  frame later, and a neighbour of the wrong model is ignored.

## Polyphony

Rack carries up to 16 channels per cable (`PORT_MAX_CHANNELS`).

- **The module owns the voice count.** Choose a primary input (usually pitch or audio):
  `int channels = std::max(1, inputs[PRIMARY].getChannels());` Some modules take the maximum over several inputs
  instead. Unpatched means one voice.
- **Secondary inputs** use `getPolyVoltage(c)`: a mono cable returns channel 0 for every voice (broadcast); a poly
  cable with fewer channels gives 0 V to the missing ones, because the engine zeroes channels above the cable's
  count. Use `getNormalPolyVoltage(normal, c)` for inputs with a default when unpatched.
- **Outputs**: call `outputs[OUT].setChannels(channels)` every frame. On a connected output it zeroes the channels
  above the new count; on an unconnected output it does nothing. `setChannels(0)` means 1.
- **Changing counts**: voices that become active should start clean (reset their state), not resume whatever they
  held when they were last used. See `activeChannels` in the oscillator in [dsp-patterns.md](dsp-patterns.md).
- **Monophonic modules** sum polyphonic audio with `getVoltageSum()` and read CV with `getVoltage()` (channel 0).
  Tag modules that handle polyphony `Polyphonic` in `plugin.json`.
- Checked with the oscillator: one voice when unpatched, four voices from a four-channel pitch cable, a mono FM
  cable reaching all voices, a two-channel FM cable leaving the other voices unmodulated, the output shrinking with
  the input, and returning voices starting from phase 0.

Disconnected ports have 0 channels and `isConnected()` false. In tests without the engine, simulate a cable by
setting `port.channels` directly, as the engine does; see [testing.md](testing.md).
