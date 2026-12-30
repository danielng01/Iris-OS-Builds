#pragma once
#include "HtmlViewWnd.h"
#include "script.h"
#include "web_history.h"
#include "home.h"
#include <psapi.h>
#include <deque>
#include <thread>
#include <stdexcept>
#include <sstream>
#include <commdlg.h>
#include <shellapi.h>
#include <gdiplus.h>

constexpr int Back=101,Forward=102,Reload=103,Home=104,OpenFileButton=105,Address=106;
struct Transfer {
    std::atomic<bool> done{false};
    Response result;
};
class CBrowserWnd {
public:
    HWND wnd=nullptr,bar=nullptr,status=nullptr,buttons[5]{};
    HFONT font=nullptr;
    CHTMLViewWnd view;
    web_history history;
    std::unique_ptr<Script> js;
    std::shared_ptr<std::atomic<int>> generation=std::make_shared<std::atomic<int>>(0);
    std::shared_ptr<Transfer> active;
    std::deque<Request> queue;
    std::set<Wide> scheduled;
    Wide url,pending;
    Str markup,notice;
    size_t imageBytes=0,styleBytes=0;
    int alerts=0,scriptCount=0,historyStep=0;
    bool running=false,waiting=false,needsLayout=false,ready=false,stop=false;
    ULONGLONG lastStatus=0;
    ~CBrowserWnd(){++*generation;if(font)DeleteObject(font);}
    void create();
    void resize();
    void choose();
    bool key(MSG& m);
    void command(int id);
    void refreshStatus(){
        PROCESS_MEMORY_COUNTERS_EX c{};c.cb=sizeof(c);
        GetProcessMemoryInfo(GetCurrentProcess(),(PROCESS_MEMORY_COUNTERS*)&c,sizeof(c));
        Wide text=L"  "+std::to_wstring(c.WorkingSetSize/1000000)+L" MB RAM    /    "+
         std::to_wstring(c.PrivateUsage/1000000)+L" MB commit    |    ";
        if(waiting||active||!queue.empty())text+=L"Зареждане…    ";
        text+=notice.empty()?L"LiteBrowser":wide(notice.substr(0,160));
        SetWindowTextW(status,text.c_str());
        EnableWindow(buttons[0],history.canBack());EnableWindow(buttons[1],history.canForward());
        lastStatus=GetTickCount64();
    }
    void schedule(Kind k,const Wide& u,Str id={}){
        Request r{k,u,id,generation->load()};
        if(k==Main||k==JavaScript)queue.push_front(r);else queue.push_back(r);
    }
    void startIO(){
        if(active||queue.empty())return;
        Request r=queue.front();queue.pop_front();active=std::make_shared<Transfer>();
        std::thread([t=active,r,g=generation](){
            try {t->result=readResource(r,*g);}
            catch(...){t->result.request=r;t->result.problem="Resource error";}
            t->done.store(true);
        }).detach();
    }
    void begin(Wide target,bool replace=false){
        ++*generation;queue.clear();scheduled.clear();js.reset();ready=waiting=needsLayout=false;
        scriptCount=alerts=0;imageBytes=styleBytes=0;
        markup.clear();notice.clear();view.m_left=view.m_top=0;
        auto& p=view.page;p.m_doc.reset();p.images.clear();p.surfaces.clear();p.effects={};p.styles.clear();p.m_caption.clear();p.clicked.clear();
        p.original=p.base=utf8(target);view.update_scroll();
        url=target;history.url_opened(url,replace);
        SetWindowTextW(bar,url.c_str());SetWindowTextW(wnd,L"LiteBrowser");SetFocus(view.m_hWnd);
        if(url==L"about:home")load(home);
        else if(url==L"about:blank")load("<!doctype html><body></body>");
        else if(remote(url)||local(url)){waiting=true;schedule(Main,url);}
        else load("<h2>Unsupported address</h2>");
        refreshStatus();
    }
    void navigate(Str ref){
        if(ref.empty())return;
        Wide u=combine(wide(view.page.base),wide(ref));
        if(!allowed(url,u)&&!(url==L"about:home"&&remote(u))){notice="Blocked address";return;}
        if(u.find(L'#')!=Wide::npos&&url.substr(0,url.find(L'#'))==u.substr(0,u.find(L'#'))){
            fragment(u);return;
        }
        pending=u;
    }
    void fragment(const Wide& u){
        auto n=u.find(L'#');if(n==Wide::npos||!view.page.m_doc)return;
        auto hash=utf8(u.substr(n+1));
        if(hash.empty())view.scroll_to(0,0);
        else if(hash.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")==Str::npos){
            auto e=view.page.m_doc->root()->select_one("#"+hash);
            if(e)view.scroll_to(0,(int)e->get_placement().y);
        }
    }
    Str host(const Str& op,const Str& v){
        if(op=="effect"){
            view.page.effects.update(v);InvalidateRect(view.m_hWnd,nullptr,FALSE);return {};
        }
        if(op=="canvas"){
            auto result=view.page.canvasCommand(v);
            if(result.empty())InvalidateRect(view.m_hWnd,nullptr,FALSE);
            return result;
        }
        if(op=="url")return utf8(url);
        if(op=="go")navigate(v);
        if(op=="back")historyStep=-1;
        if(op=="forward")historyStep=1;
        if(op=="error"||op=="log"){notice=v.substr(0,180);OutputDebugStringW((wide(notice)+L"\n").c_str());}
        if((op=="alert"||op=="confirm")&&alerts++<8){
            int result=MessageBoxW(wnd,wide(v.substr(0,3000)).c_str(),(L"LiteBrowser  |  "+url.substr(0,130)).c_str(),
              MB_ICONINFORMATION|(op=="alert"?MB_OK:MB_YESNO));
            return result==IDYES?"1":"";
        }
        if(op=="fetch"){
            auto i=v.find(' ');if(i==Str::npos||i>12||queue.size()>48)return {};
            Wide u=combine(url,wide(v.substr(i+1)));
            if(!allowed(url,u,true))return {};
            schedule(Fetch,u,v.substr(0,i));return "1";
        }
        return {};
    }
    void load(const Str& html){
        waiting=false;
        js=std::make_unique<Script>([this](const Str& k,const Str& s){return host(k,s);});
        if(js->send("init",html)!="ok"){
            js.reset();markup="<h2>Page exceeds the document limit</h2>";needsLayout=true;return;
        }
        js->send("resize",std::to_string(view.page.width)+" "+std::to_string(view.page.height));
        runScripts();
    }
    void runScripts(){
        while(++scriptCount<=64){
            Str code=js->send("next");if(code.empty())break;
            if(code[0]=='@'){
                auto u=combine(url,wide(code.substr(1)));
                if(!allowed(url,u)){notice="Blocked script URL";continue;}
                schedule(JavaScript,u);return;
            }
            js->eval(code.substr(1),utf8(url));
            if(!pending.empty())return;
            if(!js->error.empty()&&js->error.find("interrupted")!=Str::npos)break;
        }
        js->send("ready");ready=true;
    }
    void receive(Response& res){
        if(res.request.generation!=generation->load())return;
        auto kind=res.request.kind;
        Str key=utf8(res.request.url);
        if(kind==Main){
            waiting=false;
            if(!res.problem.empty()){
                notice=res.problem;
                load("<!doctype html><title>Грешка</title><h2>Страницата не се зареди.</h2><p>"+res.problem+"</p><p>Натисни F5 за нов опит.</p>");
                return;
            }
            url=res.url;view.page.original=view.page.base=utf8(url);
            history.url_opened(url,true);SetWindowTextW(bar,url.c_str());
            notice=local(url)?"Local file":"HTTP "+std::to_string(res.status);
            load(res.bytes);
        }else if(kind==JavaScript&&js){
            if(res.problem.empty())js->eval(res.bytes,key);else notice=res.problem;
            runScripts();
        }else if(kind==Fetch&&js){
            js->send("response",res.request.id+" "+std::to_string(res.status)+" "+res.bytes);
        }else if(kind==Style&&res.status&&styleBytes+res.bytes.size()<=1400000){
            if(js)js->send("sheet",key+"\n"+res.bytes);
            styleBytes+=res.bytes.size();view.page.styles[key]=std::move(res.bytes);needsLayout=true;
        }else if(kind==ImageFile&&res.status){
            auto img=decodeImage(res.bytes,imageBytes);if(img){view.page.images[key]=img;needsLayout=true;}
        }
    }
    void draw(){
        bool initial=markup.empty();
        if(js){
            auto source=js->send("draw");
            if(!source.empty()){
                if(source.size()>2000000||std::count(source.begin(),source.end(),'<')>18000){notice="DOM size limit";return;}
                markup=std::move(source);needsLayout=true;
            }
        }
        if(!needsLayout)return;
        needsLayout=false;view.page.layout(markup);
        view.update_scroll();if(initial)fragment(url);
        auto title=wide(view.page.m_caption.substr(0,160));
        SetWindowTextW(wnd,title.empty()?L"LiteBrowser":(title+L"   |   LiteBrowser").c_str());
    }
    void tick(){
        if(running)return;
        running=true;
        try{
            if(stop){
                stop=false;++*generation;queue.clear();waiting=false;notice="Stopped";
                if(js&&!ready){ready=true;js->send("ready");}
            }
            if(historyStep){
                Wide dest;
                if(historyStep<0?history.back(dest):history.forward(dest))begin(dest,true);
                historyStep=0;
            }else if(!pending.empty()){
                Wide dest;dest.swap(pending);begin(dest);
            }
            if(active&&active->done.load()){auto t=std::move(active);receive(t->result);}
            if(js&&ready)js->send("tick");
            draw();startIO();
            if(GetTickCount64()-lastStatus>=400)refreshStatus();
        } catch(...){
            ++*generation;queue.clear();js.reset();view.page.m_doc.reset();markup.clear();
            view.page.images.clear();view.page.surfaces.clear();view.page.effects={};view.page.styles.clear();needsLayout=waiting=false;
            notice="Page stopped: resource limit";InvalidateRect(view.m_hWnd,nullptr,TRUE);
        }
        running=false;
    }
};
