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
