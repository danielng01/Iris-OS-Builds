#pragma once
#include "web_page.h"
#include "platform.h"
#include <windowsx.h>
// LiteBrowser viewport. The window now owns the page and always calls
// litehtml on the UI thread, so drawing and hit testing need no cross-thread locks.
class CHTMLViewWnd {
public:
    HWND m_hWnd=nullptr;
    web_page page;
    int m_top=0,m_left=0,m_max_top=0,m_max_left=0;
    void scroll_to(int left,int top){
        m_top=std::clamp(top,0,m_max_top);m_left=std::clamp(left,0,m_max_left);
        SetScrollPos(m_hWnd,SB_VERT,m_top,TRUE);SetScrollPos(m_hWnd,SB_HORZ,m_left,TRUE);
        InvalidateRect(m_hWnd,nullptr,FALSE);
    }
    void update_scroll(){
        int h=page.m_doc?(int)std::clamp(page.m_doc->height(),0.f,10000000.f):0;
        int w=page.m_doc?(int)std::clamp(page.m_doc->width(),0.f,10000000.f):0;
        m_max_top=std::max(0,h-page.height);m_max_left=std::max(0,w-page.width);
        SCROLLINFO si{sizeof(si),SIF_PAGE|SIF_RANGE|SIF_DISABLENOSCROLL};
        si.nMax=std::max(0,h-1);si.nPage=page.height;SetScrollInfo(m_hWnd,SB_VERT,&si,TRUE);
        si.nMax=std::max(0,w-1);si.nPage=page.width;SetScrollInfo(m_hWnd,SB_HORZ,&si,TRUE);
        scroll_to(m_left,m_top);
    }
    void OnScroll(int bar,int flags){
        bool v=bar==SB_VERT;
        SCROLLINFO si{sizeof(si),SIF_TRACKPOS};GetScrollInfo(m_hWnd,bar,&si);
        int p=v?m_top:m_left, step=std::max(16,(v?page.height:page.width)-16);
        switch(flags){
        case SB_LINEDOWN:p+=24;break;case SB_LINEUP:p-=24;break;
        case SB_PAGEDOWN:p+=step;break;case SB_PAGEUP:p-=step;break;
        case SB_THUMBTRACK:case SB_THUMBPOSITION:p=si.nTrackPos;break;
        case SB_TOP:p=0;break;case SB_BOTTOM:p=v?m_max_top:m_max_left;break;
        }
        scroll_to(v?m_left:p,v?p:m_top);
    }
    void mouse(UINT msg,int x,int y){
        if(!page.m_doc)return;
        litehtml::position::vector redraw_boxes;
        auto& doc=page.m_doc;
        if(msg==WM_MOUSELEAVE)doc->on_mouse_leave(redraw_boxes);
        else {
            doc->on_mouse_over(x+m_left,y+m_top,x,y,redraw_boxes);
            if(msg==WM_LBUTTONDOWN)doc->on_lbutton_down(x+m_left,y+m_top,x,y,redraw_boxes);
            if(msg==WM_LBUTTONUP)doc->on_lbutton_up(x+m_left,y+m_top,x,y,redraw_boxes);
        }
        for(auto& box:redraw_boxes){
            box.x-=m_left;box.y-=m_top;
            RECT r{(LONG)box.left(),(LONG)box.top(),(LONG)box.right()+1,(LONG)box.bottom()+1};
            InvalidateRect(m_hWnd,&r,FALSE);
        }
        SetCursor(LoadCursor(nullptr,page.m_cursor=="pointer"?IDC_HAND:page.m_cursor=="text"?IDC_IBEAM:IDC_ARROW));
    }
    void paint(){
        PAINTSTRUCT ps{};HDC dc=BeginPaint(m_hWnd,&ps);auto r=ps.rcPaint;
        int w=r.right-r.left,h=r.bottom-r.top;
        HDC buf=CreateCompatibleDC(dc);
        HBITMAP bmp=buf&&w>0&&h>0&&1LL*w*h<=2500000?CreateCompatibleBitmap(dc,w,h):nullptr;
        HGDIOBJ old=nullptr;
        if(bmp){old=SelectObject(buf,bmp);SetViewportOrgEx(buf,-r.left,-r.top,nullptr);}
        HDC out=bmp?buf:dc;
        FillRect(out,&r,(HBRUSH)GetStockObject(WHITE_BRUSH));
        if(page.m_doc){
            lh::position clip((float)r.left,(float)r.top,(float)w,(float)h);
            page.painting=(web_page::DC)out;
            page.m_doc->draw(page.painting,-m_left,-m_top,&clip);
            while(page.clips)page.del_clip();
            page.painting=0;
        }
        if(bmp){
            BitBlt(dc,r.left,r.top,w,h,buf,r.left,r.top,SRCCOPY);
            SelectObject(buf,old);DeleteObject(bmp);
        }
        if(buf)DeleteDC(buf);
        EndPaint(m_hWnd,&ps);
    }
};
