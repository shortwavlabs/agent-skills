// Any Faust class behind the Kernel interface. Generated code needs four names from its surroundings: FAUSTFLOAT,
// dsp, UI and Meta. Defining them here shows that the Faust headers are a convenience and not a dependency.
#include "kernel.hpp"

#include <cstring>
#include <map>
#include <string>

#define FAUSTFLOAT float

struct Meta {
  virtual ~Meta() = default;
  virtual void declare(const char* key, const char* value) = 0;
};

struct UI {
  virtual ~UI() = default;
  virtual void openTabBox(const char*) {}
  virtual void openHorizontalBox(const char*) {}
  virtual void openVerticalBox(const char*) {}
  virtual void closeBox() {}
  virtual void declare(FAUSTFLOAT*, const char*, const char*) {}
  virtual void addButton(const char* l, FAUSTFLOAT* z) { add(l, z); }
  virtual void addCheckButton(const char* l, FAUSTFLOAT* z) { add(l, z); }
  virtual void addVerticalSlider(const char* l, FAUSTFLOAT* z, FAUSTFLOAT, FAUSTFLOAT, FAUSTFLOAT, FAUSTFLOAT) { add(l, z); }
  virtual void addHorizontalSlider(const char* l, FAUSTFLOAT* z, FAUSTFLOAT, FAUSTFLOAT, FAUSTFLOAT, FAUSTFLOAT) { add(l, z); }
  virtual void addNumEntry(const char* l, FAUSTFLOAT* z, FAUSTFLOAT, FAUSTFLOAT, FAUSTFLOAT, FAUSTFLOAT) { add(l, z); }
  virtual void addHorizontalBargraph(const char*, FAUSTFLOAT*, FAUSTFLOAT, FAUSTFLOAT) {}
  virtual void addVerticalBargraph(const char*, FAUSTFLOAT*, FAUSTFLOAT, FAUSTFLOAT) {}
  std::map<std::string, FAUSTFLOAT*> zones;
  void add(const char* l, FAUSTFLOAT* z) { zones[l] = z; }
};

struct dsp {
  virtual ~dsp() = default;
};

#include "generated.hpp"

struct Adapter : Kernel {
  Generated g;
  UI ui;
  Adapter() { g.buildUserInterface(&ui); }
  int inputs() const override { return const_cast<Generated&>(g).getNumInputs(); }
  int outputs() const override { return const_cast<Generated&>(g).getNumOutputs(); }
  void init(double rate) override { g.init((int)rate); }
  void rate(double hz) override { Generated::classInit((int)hz); g.instanceConstants((int)hz); }   // init() would reset the controls
  void reset() override { g.instanceClear(); }
  bool set(const char* name, double v) override {
    const auto z = ui.zones.find(name);
    if (z == ui.zones.end()) return false;
    *z->second = (FAUSTFLOAT)v;
    return true;
  }
  void process(int n, const float* const* in, float* const* out) override {
    g.compute(n, const_cast<float**>(in), const_cast<float**>(out));
  }
};

Kernel* make_kernel(const char*) { return new Adapter; }
