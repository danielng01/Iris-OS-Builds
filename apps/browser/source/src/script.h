#pragma once
#include <string>
#include <functional>
#include <chrono>
#include <quickjs.h>

class Script final {
    JSRuntime* rt = nullptr;
    JSContext* ctx = nullptr;
    JSValue dispatch = JS_UNDEFINED;
    std::chrono::steady_clock::time_point deadline, origin=std::chrono::steady_clock::now();
    static int interrupt(JSContext*, void*);
    static JSValue bridge(JSContext*, JSValueConst, int, JSValueConst*);
    void check(JSValue);
    void jobs();
public:
    using Host = std::function<std::string(const std::string&,const std::string&)>;
    Host host;
    std::string error;
    explicit Script(Host h);
    Script(const Script&) = delete;
    ~Script();
    std::string send(const std::string& action,const std::string& data={});
    bool eval(const std::string& code,const std::string& file);
};
