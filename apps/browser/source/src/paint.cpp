#include "web_page.h"
#include "platform.h"
#include <shlwapi.h>
#include <gdiplus.h>
namespace gp=Gdiplus;
namespace {
int px(float x){return std::isfinite(x)?(int)std::round(std::clamp(x,-1000000.f,1000000.f)):0;}
gp::Color pageInk(const PaintTransform& k,lh::web_color c){
    return gp::Color((BYTE)std::round(c.alpha*k.alpha),c.red,c.green,c.blue);
}
void applyEffect(gp::Graphics& g,const PaintTransform& k){
    gp::Matrix m(k.a,k.b,k.c,k.d,k.e,k.f);
    if(!m.IsInvertible())g.SetClip(gp::RectF(0,0,0,0));
    else if(!m.IsIdentity())g.SetTransform(&m);
}
COLORREF rgb(lh::web_color c){return RGB(c.red,c.green,c.blue);}
HDC measure(){static HDC dc=CreateCompatibleDC(nullptr);return dc;}
struct Picture{
    IStream* stream=nullptr;
    gp::Bitmap* bitmap=nullptr;
    ~Picture(){delete bitmap;if(stream)stream->Release();}
};
void shape(gp::GraphicsPath& path,const lh::position& b,float radius){
    float d=std::min({2*radius,b.width,b.height});
    if(d<=1){path.AddRectangle(gp::RectF(b.x,b.y,b.width,b.height));return;}
    path.AddArc(b.x,b.y,d,d,180.f,90.f);path.AddArc(b.right()-d,b.y,d,d,270.f,90.f);
    path.AddArc(b.right()-d,b.bottom()-d,d,d,0.f,90.f);path.AddArc(b.x,b.bottom()-d,d,d,90.f,90.f);
    path.CloseFigure();
}
void clip(gp::Graphics& g,const lh::background_layer& l){
    gp::GraphicsPath path;shape(path,l.border_box,l.border_radius.top_left_x);
    if(!l.is_root)g.SetClip(&path,gp::CombineModeIntersect);
    auto& b=l.clip_box;g.SetClip(gp::RectF(b.x,b.y,b.width,b.height),gp::CombineModeIntersect);
    g.SetSmoothingMode(gp::SmoothingModeAntiAlias);
}
}
#include "canvas_native.h"
std::shared_ptr<void> decodeImage(const Str& s,size_t& total){
    if(s.empty()||total+s.size()>12000000)return {};
    auto pic=std::make_shared<Picture>();
    pic->stream=SHCreateMemStream((const BYTE*)s.data(),(UINT)s.size());if(!pic->stream)return {};
    auto b=pic->bitmap=gp::Bitmap::FromStream(pic->stream);
    if(!b||b->GetLastStatus()!=gp::Ok)return {};
    size_t w=b->GetWidth(),h=b->GetHeight();
    if(!w||!h||w>4096||h>4096||total+s.size()+w*h*4>12000000)return {};
    total+=s.size()+w*h*4;return pic;
}
web_page::DC web_page::create_font(const lh::font_description& d,const lh::document*,lh::font_metrics* f){
    auto name=wide(d.family.substr(0,d.family.find(',')));
    name.erase(std::remove_if(name.begin(),name.end(),[](wchar_t c){return c==L'\''||c==L'"';}),name.end());
    if(name==L"monospace")name=L"Consolas";else if(name==L"serif")name=L"Georgia";else if(name.empty()||name==L"sans-serif")name=L"Segoe UI";
    auto font=CreateFontW(-std::clamp(px(d.size),1,512),0,0,0,d.weight,d.style==lh::font_style_italic,
        !!(d.decoration_line&lh::text_decoration_line_underline),!!(d.decoration_line&lh::text_decoration_line_line_through),
        DEFAULT_CHARSET,0,0,CLEARTYPE_QUALITY,0,name.c_str());
    HDC dc=measure();auto old=SelectObject(dc,font);TEXTMETRICW t{};GetTextMetricsW(dc,&t);
    SIZE ch{};GetTextExtentPoint32W(dc,L"0",1,&ch);SelectObject(dc,old);
    f->font_size=d.size;f->height=(float)t.tmHeight;f->ascent=(float)t.tmAscent;f->descent=(float)t.tmDescent;
    f->x_height=t.tmAscent*.63f;f->ch_width=(float)ch.cx;f->sub_shift=f->super_shift=d.size*.3f;
    return (DC)font;
}
void web_page::delete_font(DC f){DeleteObject((HFONT)f);}
float web_page::text_width(const char* s,DC f){
    auto w=wide(s);auto dc=measure();auto old=SelectObject(dc,(HFONT)f);
    SIZE z{};GetTextExtentPoint32W(dc,w.c_str(),(int)w.size(),&z);SelectObject(dc,old);return (float)z.cx;
}
void web_page::draw_text(DC h,const char* s,DC f,Color c,const Box& b){
    if(!c.alpha)return;
    const auto& k=effects.current;
    if(k.alpha<=0)return;
    HDC dc=(HDC)h;auto w=wide(s);
    if(k.alpha<1||c.alpha<255||k.a!=1||k.d!=1||k.b||k.c||k.e||k.f){
        LOGFONTW spec{};GetObjectW((HFONT)f,sizeof(spec),&spec);
        gp::Font font(dc,&spec);
        gp::Graphics g(dc);applyEffect(g,k);
        gp::SolidBrush fill(pageInk(k,c));
        g.SetTextRenderingHint(gp::TextRenderingHintAntiAliasGridFit);
        g.DrawString(w.c_str(),(int)w.size(),&font,gp::PointF(b.x,b.y),gp::StringFormat::GenericTypographic(),&fill);
        return;
    }
    auto old=SelectObject(dc,(HFONT)f);
    SetBkMode(dc,TRANSPARENT);SetTextColor(dc,rgb(c));TextOutW(dc,px(b.x),px(b.y),w.c_str(),(int)w.size());SelectObject(dc,old);
}
void web_page::transform_text(Str& s,lh::text_transform t){
    auto w=wide(s);if(w.empty())return;
    if(t==lh::text_transform_uppercase)CharUpperBuffW(w.data(),(DWORD)w.size());
    if(t==lh::text_transform_lowercase)CharLowerBuffW(w.data(),(DWORD)w.size());
    if(t==lh::text_transform_capitalize)CharUpperBuffW(w.data(),1);
    s=utf8(w);
}
void web_page::draw_list_marker(DC h,const lh::list_marker& m){
    auto b=m.pos;
    if(m.marker_type==lh::list_style_type_decimal){
        auto s=std::to_string(m.index)+".";b.x-=text_width(s.c_str(),m.font);draw_text(h,s.c_str(),m.font,m.color,b);return;
    }
    gp::Graphics g((HDC)h);applyEffect(g,effects.current);gp::SolidBrush fill(pageInk(effects.current,m.color));g.FillEllipse(&fill,b.x,b.y,b.width,b.height);
}
void web_page::get_image_size(const char* s,const char* b,lh::size& z){
    z={};auto it=images.find(imageURL(s,b));if(it==images.end())return;
    auto bmp=((Picture*)it->second.get())->bitmap;z=lh::size((float)bmp->GetWidth(),(float)bmp->GetHeight());
}
void web_page::draw_image(DC h,const Layer& l,const Str& s,const Str& b){
    if(s.compare(0,10,"lb-canvas:")==0){
        auto surface=surfaces.find(std::atoi(s.c_str()+10));
        if(surface==surfaces.end())return;
        auto& src=surface->second;
        auto r=l.origin_box;
        gp::Graphics g((HDC)h);applyEffect(g,effects.current);clip(g,l);
        drawBitmap(g,static_cast<gp::Bitmap*>(src.bitmap.get()),{r.x,r.y,r.width,r.height},
            {0,0,(float)src.width,(float)src.height},effects.current.alpha);
        return;
    }
    auto it=images.find(imageURL(s.c_str(),b.c_str()));if(it==images.end())return;
    auto bmp=((Picture*)it->second.get())->bitmap;auto r=l.origin_box;
    if(r.width<1||r.height<1)return;
    gp::Graphics g((HDC)h);applyEffect(g,effects.current);clip(g,l);
    bool rx=l.repeat==lh::background_repeat_repeat||l.repeat==lh::background_repeat_repeat_x;
    bool ry=l.repeat==lh::background_repeat_repeat||l.repeat==lh::background_repeat_repeat_y;
    if(rx)r.x+=std::floor((l.clip_box.x-r.x)/r.width)*r.width;
    if(ry)r.y+=std::floor((l.clip_box.y-r.y)/r.height)*r.height;
    int count=0;
    for(float y=r.y;y<l.clip_box.bottom();y+=r.height){
        for(float x=r.x;x<l.clip_box.right();x+=r.width){
            if(effects.current.alpha==1)g.DrawImage(bmp,x,y,r.width,r.height);
            else drawBitmap(g,bmp,{x,y,r.width,r.height},{0,0,(float)bmp->GetWidth(),(float)bmp->GetHeight()},effects.current.alpha);
            if(++count>=2048)return;if(!rx)break;
        }
        if(!ry||++count>=2048)break;
    }
}
void web_page::draw_solid_fill(DC h,const Layer& l,const Color& c){
    if(!c.alpha)return;
    gp::Graphics g((HDC)h);applyEffect(g,effects.current);clip(g,l);gp::SolidBrush fill(pageInk(effects.current,c));
    auto b=l.clip_box;g.FillRectangle(&fill,b.x,b.y,b.width,b.height);
}
void web_page::draw_linear_gradient(DC h,const Layer& l,const Layer::linear_gradient& a){
    if(a.color_points.empty())return;
    gp::Graphics g((HDC)h);applyEffect(g,effects.current);clip(g,l);
    gp::LinearGradientBrush brush(gp::PointF(a.start.x,a.start.y),gp::PointF(a.end.x,a.end.y),
        pageInk(effects.current,a.color_points.front().color),pageInk(effects.current,a.color_points.back().color));
    auto b=l.clip_box;g.FillRectangle(&brush,b.x,b.y,b.width,b.height);
}
void web_page::draw_radial_gradient(DC h,const Layer& l,const Layer::radial_gradient& a){
    if(a.color_points.empty())return;
    gp::Graphics g((HDC)h);applyEffect(g,effects.current);clip(g,l);gp::GraphicsPath path;
    path.AddEllipse(a.position.x-a.radius.x,a.position.y-a.radius.y,2*a.radius.x,2*a.radius.y);
    gp::PathGradientBrush brush(&path);brush.SetCenterColor(pageInk(effects.current,a.color_points.front().color));int n=1;
    auto c=pageInk(effects.current,a.color_points.back().color);brush.SetSurroundColors(&c,&n);
    g.FillPath(&brush,&path);
}
void web_page::draw_conic_gradient(DC h,const Layer& l,const Layer::conic_gradient& a){
    if(!a.color_points.empty())draw_solid_fill(h,l,a.color_points.front().color);
}
void web_page::draw_borders(DC h,const lh::borders& b,const Box& p,bool){
    if(!b.left.width&&!b.top.width&&!b.right.width&&!b.bottom.width)return;
    gp::Graphics g((HDC)h);applyEffect(g,effects.current);g.SetSmoothingMode(gp::SmoothingModeAntiAlias);
    if(b.top.width>0&&b.top.width==b.left.width&&b.left.width==b.right.width&&b.left.width==b.bottom.width&&
       b.top.color==b.left.color&&b.top.color==b.right.color&&b.top.color==b.bottom.color){
        gp::GraphicsPath path;shape(path,p,b.radius.top_left_x);gp::Pen pen(pageInk(effects.current,b.top.color),b.top.width);
        pen.SetAlignment(gp::PenAlignmentInset);g.DrawPath(&pen,&path);return;
    }
    auto side=[&](const lh::border& border,float x,float y,float w,float ht){
        if(border.width>0){gp::SolidBrush fill(pageInk(effects.current,border.color));g.FillRectangle(&fill,x,y,w,ht);}
    };
    side(b.left,p.x,p.y,b.left.width,p.height);side(b.top,p.x,p.y,p.width,b.top.width);
    side(b.right,p.right()-b.right.width,p.y,b.right.width,p.height);
    side(b.bottom,p.x,p.bottom()-b.bottom.width,p.width,b.bottom.width);
}
void web_page::set_clip(const Box& b,const lh::border_radiuses&){
    if(painting&&SaveDC((HDC)painting)){++clips;IntersectClipRect((HDC)painting,px(b.x),px(b.y),px(b.right()),px(b.bottom()));}
}
void web_page::del_clip(){if(clips>0){RestoreDC((HDC)painting,-1);--clips;}}
