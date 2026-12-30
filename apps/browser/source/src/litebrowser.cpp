#include "BrowserWnd.h"
#include <cstdio>
using namespace std;

static LRESULT CALLBACK wndProc(HWND h,UINT m,WPARAM w,LPARAM l){
    auto app=(CBrowserWnd*)GetWindowLongPtrW(h,GWLP_USERDATA);
    if(m==WM_NCCREATE){app=(CBrowserWnd*)((CREATESTRUCTW*)l)->lpCreateParams;SetWindowLongPtrW(h,GWLP_USERDATA,(LONG_PTR)app);}
    if(!app)return DefWindowProcW(h,m,w,l);
    auto& view=app->view;
    if(h==view.m_hWnd){
        switch(m){
        case WM_ERASEBKGND:return 1;
        case WM_PAINT:view.paint();return 0;
        case WM_SETCURSOR:
            if(LOWORD(l)!=HTCLIENT)break;
            SetCursor(LoadCursor(nullptr,view.page.m_cursor=="pointer"?IDC_HAND:view.page.m_cursor=="text"?IDC_IBEAM:IDC_ARROW));return TRUE;
        case WM_VSCROLL:view.OnScroll(SB_VERT,LOWORD(w));return 0;
        case WM_HSCROLL:view.OnScroll(SB_HORZ,LOWORD(w));return 0;
        case WM_MOUSEMOVE:case WM_LBUTTONDOWN:case WM_LBUTTONUP:case WM_MOUSELEAVE:{
            if(app->running)return 0;
            if(m==WM_MOUSEMOVE){TRACKMOUSEEVENT t{sizeof(t),TME_LEAVE,h,0};TrackMouseEvent(&t);}
            if(m==WM_LBUTTONDOWN)SetFocus(h);
            view.mouse(m,GET_X_LPARAM(l),GET_Y_LPARAM(l));
            if(m==WM_LBUTTONUP&&app->js&&!view.page.clicked.empty()){
                app->running=true;Str id;id.swap(view.page.clicked);app->alerts=0;
                app->js->send("click",id);app->running=false;
            }
            return 0;
        }
        case WM_CHAR:
            if(!app->running&&app->js&&(w>=32||w==8||w==13)){
                app->running=true;
                app->js->send("key",w==8?"Backspace":w==13?"Enter":utf8(Wide(1,(wchar_t)w)));
                app->running=false;
            }return 0;
        }
    }else if(h==app->wnd){
        switch(m){
        case WM_SIZE:if(app->status&&w!=SIZE_MINIMIZED)app->resize();return 0;
        case WM_TIMER:app->tick();return 0;
        case WM_COMMAND:if(HIWORD(w)==BN_CLICKED)app->command(LOWORD(w));return 0;
        case WM_XBUTTONUP:app->command(GET_XBUTTON_WPARAM(w)==XBUTTON1?Back:Forward);return TRUE;
        case WM_MOUSEWHEEL:view.scroll_to(view.m_left,view.m_top-GET_WHEEL_DELTA_WPARAM(w)*90/WHEEL_DELTA);return 0;
        case WM_DROPFILES:{
            wchar_t name[4096];auto drop=(HDROP)w;
            if(DragQueryFileW(drop,0,name,4096))app->pending=address(name);
            DragFinish(drop);return 0;
        }
        case WM_CLOSE:if(!app->running)DestroyWindow(h);return 0;
        case WM_DESTROY:PostQuitMessage(0);return 0;
        }
    }
    return DefWindowProcW(h,m,w,l);
}
void CBrowserWnd::create(){
    auto instance=GetModuleHandleW(nullptr);
    WNDCLASSW cls{};cls.hInstance=instance;cls.lpszClassName=L"LiteBrowserWindow";cls.lpfnWndProc=wndProc;
    cls.hIcon=LoadIconW(nullptr,IDI_APPLICATION);cls.hCursor=LoadCursorW(nullptr,IDC_ARROW);
    cls.hbrBackground=(HBRUSH)(COLOR_BTNFACE+1);RegisterClassW(&cls);
    wnd=CreateWindowExW(WS_EX_ACCEPTFILES,cls.lpszClassName,L"LiteBrowser",WS_OVERLAPPEDWINDOW|WS_CLIPCHILDREN,
        CW_USEDEFAULT,CW_USEDEFAULT,1060,760,nullptr,nullptr,instance,this);
    if(!wnd)throw runtime_error("Window creation failed");
    font=CreateFontW(-16,0,0,0,400,0,0,0,DEFAULT_CHARSET,0,0,CLEARTYPE_QUALITY,0,L"Segoe UI");
    auto child=[&](const wchar_t* type,const wchar_t* name,DWORD style,int id,DWORD ex=0){
        HWND h=CreateWindowExW(ex,type,name,WS_VISIBLE|WS_CHILD|style,0,0,0,0,wnd,(HMENU)(INT_PTR)id,instance,this);
        if(!h)throw runtime_error("Control creation failed");
        SendMessageW(h,WM_SETFONT,(WPARAM)font,TRUE);return h;
    };
    const wchar_t* labels[]={L"←",L"→",L"↻",L"Начало",L"Файл"};
    for(int i=0;i<5;i++)buttons[i]=child(L"BUTTON",labels[i],BS_PUSHBUTTON,Back+i);
    bar=child(L"EDIT",L"",ES_AUTOHSCROLL,Address,WS_EX_CLIENTEDGE);
    SendMessageW(bar,EM_SETLIMITTEXT,8192,0);
    view.m_hWnd=child(cls.lpszClassName,L"",WS_VSCROLL|WS_HSCROLL|WS_CLIPSIBLINGS,200);
    status=child(L"STATIC",L"",SS_LEFT|SS_CENTERIMAGE|SS_NOPREFIX,201);
    view.page.resolve=[](Str base,Str ref){return utf8(combine(wide(base),wide(ref)));};
    view.page.request=[this](Str ref,bool picture){
        auto u=wide(ref);
        if(scheduled.size()>=48||!allowed(url,u)||!scheduled.insert((picture?L"i":L"s")+u).second)return;
        schedule(picture?ImageFile:Style,u);
    };
    resize();ShowWindow(wnd,SW_SHOW);UpdateWindow(wnd);SetTimer(wnd,1,25,nullptr);
}
void CBrowserWnd::resize(){
    RECT r{};GetClientRect(wnd,&r);int w=r.right,h=r.bottom;
    int x=7;
    for(int i=0;i<5;i++){
        int n=i<3?36:i==3?77:62;MoveWindow(buttons[i],x,7,n,31,TRUE);x+=n+4;
    }
    MoveWindow(bar,x+3,8,max(1,w-x-12),29,TRUE);
    MoveWindow(status,0,h-24,w,24,TRUE);MoveWindow(view.m_hWnd,0,45,w,max(1,h-69),TRUE);
    GetClientRect(view.m_hWnd,&r);
    auto& p=view.page;p.width=max(1,(int)r.right);p.height=max(1,(int)r.bottom);
    if(p.m_doc){p.m_doc->media_changed();p.m_doc->render((float)p.width);view.update_scroll();}
    if(js&&!running){running=true;js->send("resize",to_string(p.width)+" "+to_string(p.height));running=false;}
}
void CBrowserWnd::choose(){
    wchar_t file[4096]={};OPENFILENAMEW of{sizeof(of)};
    of.hwndOwner=wnd;of.lpstrFile=file;of.nMaxFile=4096;
    of.lpstrFilter=L"HTML (*.html, *.htm)\0*.html;*.htm\0All files\0*.*\0";
    of.Flags=OFN_FILEMUSTEXIST|OFN_NOCHANGEDIR;
    if(GetOpenFileNameW(&of))pending=address(file);
}
void CBrowserWnd::command(int id){
    if(running)return;
    switch(id){
    case Back:historyStep=-1;break;
    case Forward:historyStep=1;break;
    case Reload:pending=url;break;
    case Home:pending=L"about:home";break;
    case OpenFileButton:choose();break;
    }
}
bool CBrowserWnd::key(MSG& m){
    bool ctrl=GetKeyState(VK_CONTROL)<0,alt=GetKeyState(VK_MENU)<0;
    auto k=m.wParam;
    if((ctrl&&k=='L')||k==VK_F6){SetFocus(bar);SendMessageW(bar,EM_SETSEL,0,-1);return true;}
    if(ctrl&&k=='V'&&m.hwnd==view.m_hWnd&&js&&!running){
        Wide pasted;
        if(OpenClipboard(wnd)){
            auto data=GetClipboardData(CF_UNICODETEXT);
            if(data){
                auto ptr=(const wchar_t*)GlobalLock(data);
                if(ptr){pasted.assign(ptr,wcsnlen(ptr,4096));GlobalUnlock(data);}
            }
            CloseClipboard();
        }
        if(!pasted.empty()){running=true;js->send("paste",utf8(pasted));running=false;}
        return true;
    }
    if(ctrl&&k=='O'){choose();return true;}
    if((ctrl&&k=='R')||k==VK_F5){command(Reload);return true;}
    if(alt&&(k==VK_LEFT||k==VK_RIGHT||k==VK_HOME)){command(k==VK_LEFT?Back:k==VK_RIGHT?Forward:Home);return true;}
    if(k==VK_ESCAPE){stop=true;SetWindowTextW(bar,url.c_str());SetFocus(view.m_hWnd);return true;}
    if(m.hwnd==bar){
        if(ctrl&&k=='A'){SendMessageW(bar,EM_SETSEL,0,-1);return true;}
        if(k==VK_RETURN){wchar_t s[8193];GetWindowTextW(bar,s,8193);pending=address(s);return true;}
    }else if(m.hwnd==view.m_hWnd){
        int op=k==VK_DOWN?SB_LINEDOWN:k==VK_UP?SB_LINEUP:k==VK_NEXT?SB_PAGEDOWN:k==VK_PRIOR?SB_PAGEUP:k==VK_HOME?SB_TOP:k==VK_END?SB_BOTTOM:-1;
        if(op>=0){view.OnScroll(SB_VERT,op);return true;}
    }
    return false;
}
static HANDLE memoryBudget(){
    constexpr SIZE_T limit=99999744; // 24414 pages, under 100 decimal MB
    HANDLE job=CreateJobObjectW(nullptr,nullptr);if(!job)return nullptr;
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION info{};
    info.BasicLimitInformation.LimitFlags=JOB_OBJECT_LIMIT_PROCESS_MEMORY;
    info.ProcessMemoryLimit=limit;
    if(!SetInformationJobObject(job,JobObjectExtendedLimitInformation,&info,sizeof(info))||
       !AssignProcessToJobObject(job,GetCurrentProcess())||
       !SetProcessWorkingSetSizeEx(GetCurrentProcess(),256*1024,limit,QUOTA_LIMITS_HARDWS_MAX_ENABLE)){
        CloseHandle(job);return nullptr;
    }
    return job;
}
static int selfTest(CBrowserWnd& app,HANDLE job){
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION j{};
    SIZE_T lo=0,hi=0;DWORD flags=0;
    if(!QueryInformationJobObject(job,JobObjectExtendedLimitInformation,&j,sizeof(j),nullptr)||
       !(j.BasicLimitInformation.LimitFlags&JOB_OBJECT_LIMIT_PROCESS_MEMORY)||j.ProcessMemoryLimit>100000000||
       !GetProcessWorkingSetSizeEx(GetCurrentProcess(),&lo,&hi,&flags)||
       !(flags&QUOTA_LIMITS_HARDWS_MAX_ENABLE)||hi>100000000)return 10;
    if(!allowed(L"https://example.org/a",L"https://example.org/api",true)||
        allowed(L"https://example.org/a",L"http://example.org/api",true)||
        allowed(L"https://example.org/",L"file:///C:/test.html")||
        allowed(L"https://example.org/",L"https://elsewhere.org/",true))return 11;
    app.pending=L"about:home";app.tick();
    auto& p=app.view.page;
    if(!p.m_doc||!app.js||!app.js->error.empty())return 12;
    auto btn=p.m_doc->root()->select_one("#count");if(!btn)return 13;
    auto b=btn->get_placement();
    LPARAM point=MAKELPARAM((int)(b.x+b.width/2),(int)(b.y+b.height/2));
    SendMessageW(app.view.m_hWnd,WM_LBUTTONDOWN,MK_LBUTTON,point);
    SendMessageW(app.view.m_hWnd,WM_LBUTTONUP,0,point);
    app.tick();UpdateWindow(app.view.m_hWnd);
    if(app.markup.find(">1</span>")==Str::npos)return 14;
    app.begin(L"about:blank");
    app.load(R"HTML(<style>
      @keyframes slide{from{transform:translateX(0px)}to{transform:translateX(40px)}}
      canvas{animation:slide 1s linear -500ms both paused}
      </style><canvas width="24" height="24" id="sample"></canvas>
      <script>
      const canvas=document.getElementById('sample'),ctx=canvas.getContext('2d');
      ctx.fillStyle='#ff0000';ctx.fillRect(0,0,24,24);
      ctx.clearRect(0,0,4,4);
      if(ctx.getImageData(1,1,1,1).data[3]!==0)throw Error('clearRect');
      ctx.beginPath();ctx.arc(12,12,6,0,Math.PI*2);ctx.fillStyle='blue';ctx.fill();
      if(ctx.getImageData(12,12,1,1).data.join()!=='0,0,255,255')throw Error('arc');
      if(ctx.getImageData(6,2,1,1).data.join()!=='255,0,0,255')throw Error('fillRect');
      </script>)HTML");
    app.draw();UpdateWindow(app.view.m_hWnd);
    if(!app.js||!app.js->error.empty()||p.surfaces.size()!=1||!p.m_doc)return 16;
    auto sample=p.m_doc->root()->select_one("#sample");
    if(!sample||!p.effects.push(sample->get_attr("data-lb"),sample->get_placement()))return 17;
    float shift=p.effects.current.e;p.effects.pop();
    if(std::abs(shift-20.f)>.01f)return 17;
    PROCESS_MEMORY_COUNTERS_EX c{};c.cb=sizeof(c);
    if(!GetProcessMemoryInfo(GetCurrentProcess(),(PROCESS_MEMORY_COUNTERS*)&c,sizeof(c))||
       c.WorkingSetSize>100000000||c.PrivateUsage>100000000)return 15;
    auto out=GetStdHandle(STD_OUTPUT_HANDLE);DWORD written=0;
    Str report="PASS: Win32 + GDI + CSS + JavaScript click + canvas pixels + animation; working set "+to_string(c.WorkingSetSize)+
         " bytes, private commit "+to_string(c.PrivateUsage)+" bytes, peak working set "+to_string(c.PeakWorkingSetSize)+" bytes.\r\n";
    WriteFile(out,report.data(),(DWORD)report.size(),&written,nullptr);
    return 0;
}
int WINAPI wWinMain(HINSTANCE,HINSTANCE,PWSTR,int){
    auto job=memoryBudget();
    if(!job){MessageBoxW(nullptr,L"Windows не разреши лимита от 100 MB. Стартирай EXE директно извън IDE.",L"LiteBrowser",MB_ICONERROR);return 2;}
    CoInitializeEx(nullptr,COINIT_APARTMENTTHREADED);
    Gdiplus::GdiplusStartupInput input;ULONG_PTR token=0;
    if(Gdiplus::GdiplusStartup(&token,&input,nullptr)!=Gdiplus::Ok)return 3;
    int result=0;
    try{
        CBrowserWnd browser;browser.create();
        int n=0;auto args=CommandLineToArgvW(GetCommandLineW(),&n);
        bool test=n>1&&Wide(args[1])==L"--self-test";
        browser.pending=n>1&&!test?address(args[1]):L"about:home";
        if(args)LocalFree(args);
        if(test){result=selfTest(browser,job);DestroyWindow(browser.wnd);}
        else browser.tick();
        MSG m{};
        while(GetMessageW(&m,nullptr,0,0)>0){
            if((m.message==WM_KEYDOWN||m.message==WM_SYSKEYDOWN)&&browser.key(m))continue;
            TranslateMessage(&m);DispatchMessageW(&m);
        }
    }catch(const exception& e){MessageBoxW(nullptr,wide(e.what()).c_str(),L"LiteBrowser",MB_ICONERROR);result=1;}
    Gdiplus::GdiplusShutdown(token);CoUninitialize();CloseHandle(job);return result;
}
