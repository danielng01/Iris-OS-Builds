#pragma once
#include <litehtml.h>
#include "canvas.h"
#include "effects.h"
#include <functional>
#include <string_view>
#include <map>
#include <set>
#include <memory>
#include <algorithm>
namespace lh=litehtml;
class web_page:public lh::document_container {
public:
    using Box=lh::position;
    using DC=lh::uint_ptr;
    using Layer=lh::background_layer;
    using Color=lh::web_color;
    using Str=std::string;
    int width=800,height=600;
    Str m_caption,m_cursor,clicked,base,original;
    std::map<Str,Str> styles;
    std::set<Str> imported;
    std::function<Str(Str,Str)> resolve;
    std::function<void(Str,bool)> request;
    std::map<Str,std::shared_ptr<void>> images;
    struct Surface {std::shared_ptr<void> bitmap; int width=0,height=0;};
    std::map<int,Surface> surfaces;
    Str canvasCommand(const Str&);
    PageEffects effects;
    bool has_effects()const override{return !effects.empty();}
    bool push_effect(const lh::element::ptr& e,const Box& box)override{
        return effects.push(e->get_attr("data-lb"),box);
    }
    void pop_effect()override{effects.pop();}
    DC painting=0;
    int clips=0;
    lh::document::ptr m_doc;
    void layout(const Str& source){
        m_doc.reset(); imported.clear();base=original;m_caption.clear();clicked.clear();
        static const std::string css=std::string(lh::master_css)+R"CSS(
          canvas{display:inline-block}
          button,span[data-field]{display:inline-block;background:#edf2f7;border:1px solid #becadb;
          padding:7px 12px;border-radius:6px;color:#172131;cursor:pointer}
          span[data-field]{min-width:110px;background:white;cursor:text}
          button:hover{background:#dce7f3} [hidden]{display:none}
        )CSS";
        m_doc=lh::document::createFromString(lh::estring(source,lh::encoding::utf_8),this,css);
        if(m_doc)m_doc->render((float)width);
    }
    void set_caption(const char* s) override {m_caption=s?s:"";}
    void set_base_url(const char* s) override {if(s&&resolve)base=resolve(original,s);}
    void link(const lh::document::ptr&,const lh::element::ptr&) override {}
    void on_anchor_click(const char*,const lh::element::ptr& el) override {on_element_click(el);}
    bool on_element_click(const lh::element::ptr& el) override {
        for(auto e=el;e;e=e->parent())if(auto id=e->get_attr("data-lb")){clicked=id;return true;}
        return false;
    }
    void on_mouse_event(const lh::element::ptr&,lh::mouse_event) override {}
    void set_cursor(const char* s) override {m_cursor=s?s:"";}
    void import_css(Str& text,const Str& url,Str& from) override {
        if(!resolve||imported.size()>=24)return;
        auto u=resolve(from.empty()?base:from,url);
        if(u.empty()||!imported.insert(u).second)return;
        from=u;
        auto it=styles.find(u);
        if(it!=styles.end())text=it->second;
        else if(request)request(u,false);
    }
    void get_viewport(Box& b)const override {b=Box(0,0,(float)width,(float)height);}
    lh::element::ptr create_element(const char* tag,const lh::string_map&,const lh::document::ptr& owner)override{
        if(std::string_view(tag)=="canvas")return std::make_shared<CanvasElement>(owner);
        return nullptr;
    }
    void get_media_features(lh::media_features& m) const override{
        m.type=lh::media_type_screen;m.width=m.device_width=(float)width;m.height=m.device_height=(float)height;
        m.color=8;m.resolution=96;
    }
    void get_language(Str& l,Str& c)const override{l="bg";c="BG";}
    float pt_to_px(float p)const override{return p*4/3;}
    float get_default_font_size()const override{return 16;}
    const char* get_default_font_name()const override{return "Segoe UI";}
    Str imageURL(const char* src,const char* from){
        return resolve&&src?resolve(from&&*from?from:base,src):"";
    }
    void load_image(const char* s,const char* b,bool)override{
        if(s&&std::string_view(s).substr(0,10)=="lb-canvas:")return;
        auto u=imageURL(s,b);if(!u.empty()&&!images.count(u)&&request)request(u,true);
    }
    DC create_font(const lh::font_description&,const lh::document*,lh::font_metrics*)override;
    void delete_font(DC)override;
    float text_width(const char*,DC)override;
    void draw_text(DC,const char*,DC,Color,const Box&)override;
    void draw_list_marker(DC,const lh::list_marker&)override;
    void get_image_size(const char*,const char*,lh::size&)override;
    void draw_image(DC,const Layer&,const Str&,const Str&)override;
    void draw_solid_fill(DC,const Layer&,const Color&)override;
    void draw_linear_gradient(DC,const Layer&,const Layer::linear_gradient&)override;
    void draw_radial_gradient(DC,const Layer&,const Layer::radial_gradient&)override;
    void draw_conic_gradient(DC,const Layer&,const Layer::conic_gradient&)override;
    void draw_borders(DC,const lh::borders&,const Box&,bool)override;
    void transform_text(Str&,lh::text_transform)override;
    void set_clip(const Box&,const lh::border_radiuses&)override;
    void del_clip()override;
};
