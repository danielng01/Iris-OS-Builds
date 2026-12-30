#include "script.h"
#include <gumbo.h>
#include <stdexcept>
#include <memory>
#include <algorithm>
#include <cctype>
#include "dom.h"
#include "canvas_js.h"
#include "motion_js.h"
#include <litehtml.h>
#include <litehtml/css_parser.h>
using namespace std;
using Clock = chrono::steady_clock;
namespace {
void quote(string& s,const char* t) {
    s+='"';
    const char* hex="0123456789abcdef";
    for (;*t;++t) {
        unsigned char c=*t;
        if (c<32) { s+="\\u00"; s+=hex[c>>4]; s+=hex[c&15]; }
        else { if(c=='"' || c=='\\') s+='\\'; s+=c; }
    }
    s+='"';
}
void tree(GumboNode* n,string& s,int depth,int& count) {
    if (++count>8500 || depth>100 || s.size()>1800000) throw runtime_error("HTML tree limit");
    if (n->type!=GUMBO_NODE_ELEMENT && n->type!=GUMBO_NODE_TEMPLATE) {
        quote(s,n->v.text.text);
        return;
    }
    auto& e=n->v.element;
    string tag=gumbo_normalized_tagname(e.tag);
    if(tag.empty()){
        auto orig=e.original_tag;
        gumbo_tag_from_original_text(&orig);
        if(orig.data) tag.assign(orig.data,orig.length);
        for(char& c:tag) c=(char)tolower((unsigned char)c);
    }
    s+='[';quote(s,tag.c_str());s+=",{";
    for(unsigned i=0;i<e.attributes.length;i++){
        auto a=static_cast<GumboAttribute*>(e.attributes.data[i]);
        if(i) s+=',';
        quote(s,a->name);s+=':';quote(s,a->value);
    }
    s+="},[";
    bool first=true;
    for(unsigned i=0;i<e.children.length;++i){
        auto child=static_cast<GumboNode*>(e.children.data[i]);
        if(child->type==GUMBO_NODE_COMMENT) continue;
        if(!first) s+=',';
        first=false;
        tree(child,s,depth+1,count);
    }
    s+="]]";
}
string parse(const string& html) {
    if(html.size()>1200000 || count(html.begin(),html.end(),'<')>13000)
        throw runtime_error("HTML too large");
    GumboOptions opt=kGumboDefaultOptions; opt.max_errors=5;
    auto release=[&](GumboOutput* p){gumbo_destroy_output(&opt,p);};
    unique_ptr<GumboOutput,decltype(release)> p(gumbo_parse_with_options(&opt,html.data(),html.size()),release);
    if(!p || !p->root) throw runtime_error("Invalid document");
    int nodes=0;string s;
    tree(p->root,s,0,nodes);
    return s;
}
string jsString(JSContext* c,JSValueConst v) {
    size_t n=0; const char* t=JS_ToCStringLen(c,&n,v);
    if(!t) return {};
    string result(t,n);JS_FreeCString(c,t);return result;
}
}
int Script::interrupt(JSContext*,void* p) {return Clock::now()>static_cast<Script*>(p)->deadline;}
JSValue Script::bridge(JSContext* c,JSValueConst,int argc,JSValueConst* argv) {
    if(argc!=2 || !JS_IsString(argv[0]) || !JS_IsString(argv[1])) return JS_UNDEFINED;
    auto self=static_cast<Script*>(JS_GetContextOpaque(c));
    try {
        auto key=jsString(c,argv[0]),arg=jsString(c,argv[1]);
        if(arg.size()>2000000) return JS_ThrowRangeError(c,"Resource too large");
        auto before=Clock::now();
        string result;
        if(key=="now")result=to_string(chrono::duration<double,milli>(before-self->origin).count());
        else if(key=="color"){
            if(arg.size()<=128){
                auto tokens=litehtml::normalize(arg,litehtml::f_componentize|litehtml::f_remove_whitespace);
                litehtml::web_color color;
                if(tokens.size()==1&&litehtml::parse_color(tokens.front(),color,nullptr))
                    result=to_string((uint32_t(color.alpha)<<24)|(color.red<<16)|(color.green<<8)|color.blue);
            }
        }else result=key=="parse"?parse(arg):self->host(key,arg);
        if(key=="alert"||key=="confirm")self->deadline+=Clock::now()-before;
        return JS_NewStringLen(c,result.data(),result.size());
    } catch (const exception& e) {return JS_ThrowInternalError(c,"%s",e.what());}
}
Script::Script(Host h): host(std::move(h)) {
    rt=JS_NewRuntime();
    if(!rt) throw bad_alloc();
    JS_SetCanBlock(rt,false); JS_SetMemoryLimit(rt,16000000); JS_SetMaxStackSize(rt,512*1024);
    ctx=JS_NewContext(rt);
    if(!ctx){JS_FreeRuntime(rt);throw bad_alloc();}
    JS_SetContextOpaque(ctx,this); JS_SetInterruptHandler(rt,interrupt,this);
    deadline=Clock::now()+chrono::milliseconds(750);
    JSValue g=JS_GetGlobalObject(ctx);
    JS_SetPropertyStr(ctx,g,"__host",JS_NewCFunction(ctx,bridge,"host",2));
    JS_FreeValue(ctx,g);
    const string bindings=string(domCode)+canvasCode+motionCode+domTail;
    dispatch=JS_Eval(ctx,bindings.c_str(),bindings.size(),"lite-dom",JS_EVAL_TYPE_GLOBAL);
    check(dispatch);
}
Script::~Script(){
    JS_FreeValue(ctx,dispatch);
    JS_FreeContext(ctx);
    JS_FreeRuntime(rt);
}
void Script::check(JSValue v) {
    if(JS_IsException(v)){
        JSValue e=JS_GetException(ctx);
        error=jsString(ctx,e).substr(0,240);
        JS_FreeValue(ctx,e);
        host("error",error);
    }
}
void Script::jobs(){
    JSContext* job=nullptr;
    for(int i=0;i<64 && Clock::now()<deadline;++i){
        int n=JS_ExecutePendingJob(rt,&job);
        if(n<0) check(JS_EXCEPTION);
        if(n<=0) break;
    }
}
bool Script::eval(const string& code,const string& file) {
    deadline=Clock::now()+chrono::milliseconds(400);
    auto v=JS_Eval(ctx,code.c_str(),code.size(),file.c_str(),JS_EVAL_TYPE_GLOBAL);
    bool ok=!JS_IsException(v);
    check(v);JS_FreeValue(ctx,v);jobs();return ok;
}
string Script::send(const string& action,const string& data) {
    if(!JS_IsFunction(ctx,dispatch)) return {};
    deadline=Clock::now()+chrono::milliseconds(600);
    JSValue args[]={JS_NewString(ctx,action.c_str()),JS_NewStringLen(ctx,data.data(),data.size())};
    auto v=JS_Call(ctx,dispatch,JS_UNDEFINED,2,args);
    check(v);
    string result;
    if(JS_IsString(v)) result=jsString(ctx,v);
    JS_FreeValue(ctx,v);
    for(auto a:args) JS_FreeValue(ctx,a);
    jobs();
    return result;
}
