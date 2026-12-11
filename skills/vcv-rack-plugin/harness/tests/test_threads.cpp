// The two thread handoffs, without Rack, built with -fsanitize=thread (see check.sh).
//   test_threads          stress SnapshotBuffer and AsyncLoader; exit 0 when every check passes
//   test_threads --race   share a plain float array the way the old scope example did: ThreadSanitizer must report it
#include "SnapshotBuffer.hpp"
#include "AsyncLoader.hpp"
#include <cstdio>
#include <cstring>
#include <thread>

static int passed = 0, failed = 0;
#define CHECK(cond) do { if (cond) passed++; else { failed++; std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); } } while (0)

// The engine publishes frame k as 64 copies of k; the UI must only ever see whole frames, never going back.
static void testSnapshot() {
	SnapshotBuffer<64> buffer;
	std::atomic<bool> done{false};
	const int frames = 100000;
	std::thread engine([&] {
		for (int k = 1; k <= frames; k++) {
			float* w = buffer.writeBuffer();
			for (int i = 0; i < 64; i++)
				w[i] = (float) k;
			buffer.publish();
		}
		done = true;
	});
	bool whole = true, ordered = true;
	float last = 0.f;
	long reads = 0;
	while (!done || last < frames) {
		const float* r = buffer.latest();
		for (int i = 1; i < 64; i++)
			whole = whole && r[i] == r[0];
		ordered = ordered && r[0] >= last;
		last = r[0];
		reads++;
	}
	engine.join();
	std::printf("snapshot: %d frames published, %ld reads, last %g\n", frames, reads, last);
	CHECK(whole);
	CHECK(ordered);
	CHECK(last == frames);
}

struct Obj {
	uint32_t generation = 0;
	int payload = 0;
	static Obj* load(const std::string& path) {
		if (path == "fail")
			return nullptr;
		Obj* o = new Obj;
		o->payload = (int) path.size();
		return o;
	}
};

static void testLoader() {
	AsyncLoader<Obj> loader;
	std::atomic<bool> stop{false};
	std::atomic<uint32_t> seen{0};  // read by this thread while the engine thread writes it
	std::atomic<bool> monotonic{true};
	std::thread engine([&] {
		while (!stop) {
			const Obj* o = loader.adopt();
			if (o && o->generation != seen) {
				if (o->generation < seen || o->payload <= 0)
					monotonic = false;
				seen = o->generation;
			}
		}
	});
	for (int i = 0; i < 2000; i++)
		loader.request(i % 7 == 6 ? "fail" : "sample");
	loader.request("fail");
	for (int i = 0; i < 400 && !loader.failed(); i++)
		std::this_thread::sleep_for(std::chrono::milliseconds(5));
	CHECK(loader.failed());
	loader.request("last one");
	for (int i = 0; i < 400 && seen != loader.wantedGeneration(); i++)
		std::this_thread::sleep_for(std::chrono::milliseconds(5));
	stop = true;
	engine.join();
	std::printf("loader: final generation %u of %u, failed %d\n", seen.load(), loader.wantedGeneration(), loader.failed());
	CHECK(monotonic);
	CHECK(seen == loader.wantedGeneration());
	CHECK(!loader.failed());
}

// A data race on purpose: ThreadSanitizer must stop the program with a report.
static void race() {
	static float values[64];
	std::thread engine([] {
		for (int k = 0; k < 100000; k++)
			for (int i = 0; i < 64; i++)
				values[i] = (float) k;
	});
	float sum = 0.f;
	for (int k = 0; k < 1000; k++)
		for (int i = 0; i < 64; i++)
			sum += values[i];
	engine.join();
	std::printf("race: %g\n", sum);
}

int main(int argc, char** argv) {
	if (argc > 1 && std::strcmp(argv[1], "--race") == 0) {
		race();
		return 0;
	}
	testSnapshot();
	testLoader();
	std::printf("%d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
