#pragma once
// Included by paint.cpp so canvas and ordinary images share the same decoder.
#include <sstream>
#include <stdexcept>
namespace {
void drawBitmap(gp::Graphics& g,gp::Bitmap* bitmap,gp::RectF dst,gp::RectF src,float alpha){
    gp::ImageAttributes attr;
    gp::ColorMatrix m{};
    for(int i=0;i<5;i++)m.m[i][i]=1;
    m.m[3][3]=alpha;
    if(alpha!=1)attr.SetColorMatrix(&m);
    attr.SetWrapMode(gp::WrapModeTileFlipXY);
    g.SetPixelOffsetMode(gp::PixelOffsetModeHalf);
    g.DrawImage(bitmap,dst,src.X,src.Y,src.Width,src.Height,gp::UnitPixel,&attr);
}
struct CanvasInput {
    std::istringstream in;
    explicit CanvasInput(const Str& s):in(s){}
    template<typename T>T read(){
        T v{};if(!(in>>v))throw std::runtime_error("Canvas argument");return v;
    }
    float number(){
        float v=read<float>();
        if(!std::isfinite(v)||std::abs(v)>1000000)throw std::range_error("Canvas coordinate");
        return v;
    }
    gp::PointF point(){float x=number(),y=number();return {x,y};}
    void transform(gp::Graphics& g){
        auto a=point(),b=point(),c=point();
        gp::Matrix m(a.X,a.Y,b.X,b.Y,c.X,c.Y);
        g.SetTransform(&m);
    }
    gp::Color color(float alpha){
        auto c=read<uint32_t>();
        return gp::Color((c&0xffffff)|(uint32_t(std::round((c>>24)*alpha))<<24));
    }
    std::unique_ptr<gp::Brush> brush(){
        float alpha=std::clamp(number(),0.f,1.f);
        int count=read<int>();
        if(!count)return std::unique_ptr<gp::Brush>(new gp::SolidBrush(color(alpha)));
        if(count<2||count>64)throw std::range_error("Gradient limit");
        auto a=point(),b=point();
        std::vector<gp::Color> colors;
        std::vector<float> positions;
        for(int i=0;i<count;i++){
            float t=std::clamp(number(),0.f,1.f);
            auto ink=color(alpha);
            if(i==0&&t>0){positions.push_back(0);colors.push_back(ink);}
            positions.push_back(t);colors.push_back(ink);
        }
        if(positions.back()<1){positions.push_back(1);colors.push_back(colors.back());}
        auto brush=new gp::LinearGradientBrush(a,b,colors.front(),colors.back());
        brush->SetInterpolationColors(colors.data(),positions.data(),(int)colors.size());
        return std::unique_ptr<gp::Brush>(brush);
    }
    void path(gp::GraphicsPath& p){
        gp::PointF last{},start{};
        char cmd;
        int n=0;
        while(in>>cmd){
            if(++n>32768)throw std::range_error("Path limit");
            if(cmd=='M'){p.StartFigure();last=start=point();}
            else if(cmd=='L'){auto end=point();p.AddLine(last,end);last=end;}
            else if(cmd=='C'){auto a=point(),b=point(),c=point();p.AddBezier(last,a,b,c);last=c;}
            else if(cmd=='Z'){p.CloseFigure();last=start;}
            else throw std::runtime_error("Canvas path");
        }
    }
};
Str pixels(gp::Bitmap& bmp,CanvasInput& cmd,bool write,const Str& data){
    int x=(int)cmd.number(),y=(int)cmd.number(),w=cmd.read<int>(),h=cmd.read<int>();
    if(w<=0||h<=0||1LL*w*h>200000||(write&&data.size()!=size_t(w*h*8)))
        throw std::range_error("ImageData size");
    const char* hex="0123456789abcdef";
    auto digit=[](char c){return c>='a'&&c<='f'?c-'a'+10:c>='0'&&c<='9'?c-'0':0;};
    Str out;
    if(!write)out.reserve(w*h*8);
    int bw=(int)bmp.GetWidth(),bh=(int)bmp.GetHeight();
    for(int j=0;j<h;j++)for(int i=0;i<w;i++){
        bool inside=x+i>=0&&y+j>=0&&x+i<bw&&y+j<bh;
        if(write){
            if(!inside)continue;
            const char* p=data.data()+(j*w+i)*8;
            auto ch=[&](int k){return BYTE(digit(p[k])*16+digit(p[k+1]));};
            bmp.SetPixel(x+i,y+j,gp::Color(ch(6),ch(0),ch(2),ch(4)));
        }else{
            gp::Color c((gp::ARGB)0);
            if(inside)bmp.GetPixel(x+i,y+j,&c);
            for(auto b:{c.GetR(),c.GetG(),c.GetB(),c.GetA()}){out+=hex[b>>4];out+=hex[b&15];}
        }
    }
    return out;
}
}
Str web_page::canvasCommand(const Str& raw){
    auto sep=raw.find('\n');
    if(sep==Str::npos||sep>8192)return {};
    CanvasInput cmd(raw.substr(0,sep));
    int id=cmd.read<int>(),w=cmd.read<int>(),h=cmd.read<int>();
    auto op=cmd.read<Str>();
    int clipCount=0;
    if(op=="clipped"){
        clipCount=cmd.read<int>();
        if(clipCount<1||clipCount>16)throw std::range_error("Clip limit");
        op=cmd.read<Str>();
    }
    if(op=="reset"){surfaces.erase(id);return {};}
    if(w<=0||h<=0)return {};
    if(w>4096||h>4096)throw std::range_error("Canvas dimensions");
    auto it=surfaces.find(id);
    if(it==surfaces.end()||it->second.width!=w||it->second.height!=h){
        surfaces.erase(id);
        size_t used=w*h*4;
        for(auto& entry:surfaces)used+=entry.second.width*entry.second.height*4;
        if(used>12000000||surfaces.size()>=64)throw std::range_error("Canvas budget");
        std::shared_ptr<gp::Bitmap> bitmap(new gp::Bitmap(w,h,PixelFormat32bppARGB));
        if(!bitmap||bitmap->GetLastStatus()!=gp::Ok)throw std::bad_alloc();
        gp::Graphics(bitmap.get()).Clear(gp::Color((gp::ARGB)0));
        it=surfaces.emplace(id,Surface{bitmap,w,h}).first;
    }
    auto bmp=static_cast<gp::Bitmap*>(it->second.bitmap.get());
    std::vector<Str> regions;
    for(int i=0;i<clipCount;i++){
        size_t next=raw.find('\n',sep+1);
        if(next==Str::npos)throw std::runtime_error("Canvas clip");
        regions.push_back(raw.substr(sep+1,next-sep-1));
        sep=next;
    }
    auto applyClips=[&](gp::Graphics& g){
        for(const auto& region:regions){
            CanvasInput input(region);
            gp::GraphicsPath mask(input.read<int>()?gp::FillModeAlternate:gp::FillModeWinding);
            input.path(mask);
            if(mask.GetPointCount())g.SetClip(&mask,gp::CombineModeIntersect);
            else g.SetClip(gp::RectF(0,0,0,0));
        }
    };
    Str data=raw.substr(sep+1);
    if(op=="read"||op=="write")return pixels(*bmp,cmd,op=="write",data);
    if(op=="image"){
        int source=0,argc=0;
        auto params=cmd.in.tellg();
        for(int i=0;i<8;i++)cmd.number();
        source=cmd.read<int>();argc=cmd.read<int>();
        gp::Bitmap* src=nullptr;
        std::unique_ptr<gp::Bitmap> snapshot;
        if(source){
            auto entry=surfaces.find(source);
            if(entry==surfaces.end())return {};
            src=static_cast<gp::Bitmap*>(entry->second.bitmap.get());
            if(src==bmp){snapshot.reset(bmp->Clone(0,0,w,h,PixelFormat32bppARGB));src=snapshot.get();}
        }else{
            auto entry=images.find(imageURL(data.c_str(),nullptr));
            if(entry!=images.end())src=static_cast<Picture*>(entry->second.get())->bitmap;
        }
        if(!src)return {};
        gp::RectF crop(0,0,(float)src->GetWidth(),(float)src->GetHeight());
        if(argc==8){auto p=cmd.point(),s=cmd.point();crop=gp::RectF(p.X,p.Y,s.X,s.Y);}
        auto dst=cmd.point(),size=argc==2?gp::PointF(crop.Width,crop.Height):cmd.point();
        gp::Graphics g(bmp);applyClips(g);cmd.in.clear();cmd.in.seekg(params);cmd.transform(g);
        float alpha=std::clamp(cmd.number(),0.f,1.f);
        if(!cmd.read<int>())g.SetInterpolationMode(gp::InterpolationModeNearestNeighbor);
        drawBitmap(g,src,{dst.X,dst.Y,size.X,size.Y},crop,alpha);
        return {};
    }
    gp::Graphics g(bmp);applyClips(g);
    g.SetSmoothingMode(gp::SmoothingModeAntiAlias);
    auto brush=cmd.brush();
    float width=cmd.number();
    auto cap=cmd.read<Str>(),join=cmd.read<Str>();
    float offset=cmd.number();
    int count=cmd.read<int>();
    if(count<0||count>64)throw std::range_error("Dash limit");
    gp::Pen pen(brush.get(),std::clamp(width,.01f,4096.f));
    auto lineCap=cap=="round"?gp::LineCapRound:cap=="square"?gp::LineCapSquare:gp::LineCapFlat;
    pen.SetLineCap(lineCap,lineCap,gp::DashCapFlat);
    pen.SetLineJoin(join=="round"?gp::LineJoinRound:join=="bevel"?gp::LineJoinBevel:gp::LineJoinMiter);
    if(count&&width>0){
        float pattern[64];
        for(int i=0;i<count;i++)pattern[i]=cmd.number()/width;
        pen.SetDashPattern(pattern,count);pen.SetDashOffset(offset/width);
    }else for(int i=0;i<count;i++)cmd.number();
    gp::GraphicsPath path(gp::FillModeWinding);
    if(op=="path"){
        if(cmd.read<int>())path.SetFillMode(gp::FillModeAlternate);
        CanvasInput(data).path(path);
    }else if(op=="fill"||op=="stroke"||op=="clear"){
        gp::PointF points[4];
        for(auto& p:points)p=cmd.point();
        path.AddPolygon(points,4);
        if(!width&&points[0].Y==points[1].Y&&points[1].X==points[2].X)
            g.SetSmoothingMode(gp::SmoothingModeNone);
        if(op=="clear"){
            g.SetCompositingMode(gp::CompositingModeSourceCopy);
            gp::SolidBrush transparent(gp::Color((gp::ARGB)0));g.FillPath(&transparent,&path);
            return {};
        }
    }else if(op=="text"||op=="outline"||op=="measure"){
        cmd.transform(g);
        auto p=cmd.point();
        float maxWidth=cmd.number(),em=std::clamp(cmd.number(),1.f,512.f);
        int bold=cmd.read<int>(),italic=cmd.read<int>();
        int style=(bold?gp::FontStyleBold:0)|(italic?gp::FontStyleItalic:0);
        auto align=cmd.read<Str>(),base=cmd.read<Str>();
        auto split=data.find('\n');if(split==Str::npos||data.size()>32768)return {};
        auto name=wide(data.substr(0,split)),text=wide(data.substr(split+1));
        if(name==L"monospace")name=L"Consolas";
        if(name==L"serif")name=L"Times New Roman";
        gp::FontFamily family(name.c_str());
        const auto* ff=family.GetLastStatus()==gp::Ok?&family:gp::FontFamily::GenericSansSerif();
        if(!ff||!ff->GetEmHeight(style))return {};
        gp::Font font(ff,em,style,gp::UnitPixel);
        gp::StringFormat fmt(gp::StringFormat::GenericTypographic());
        fmt.SetFormatFlags(fmt.GetFormatFlags()|gp::StringFormatFlagsMeasureTrailingSpaces);
        gp::RectF box;
        g.MeasureString(text.c_str(),(int)text.size(),&font,gp::PointF(0,0),&fmt,&box);
        if(op=="measure")return std::to_string(box.Width);
        if(maxWidth<=0)return {};
        float ascent=em*ff->GetCellAscent(style)/ff->GetEmHeight(style);
        if(base=="middle")p.Y-=em/2;
        else if(base=="bottom"||base=="ideographic")p.Y-=em;
        else if(base!="top"&&base!="hanging")p.Y-=ascent;
        g.TranslateTransform(p.X,p.Y);
        if(box.Width>maxWidth)g.ScaleTransform(maxWidth/box.Width,1.f);
        float x=align=="center"?-box.Width/2:align=="right"||align=="end"?-box.Width:0.f;
        path.AddString(text.c_str(),(int)text.size(),ff,style,em,gp::PointF(x,0),&fmt);
    }else return {};
    if(width>0)g.DrawPath(&pen,&path);else g.FillPath(brush.get(),&path);
    return {};
}
