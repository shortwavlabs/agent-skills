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
