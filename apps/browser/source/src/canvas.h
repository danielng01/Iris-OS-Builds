#pragma once
#include <litehtml/el_image.h>
#include <cstdlib>

// Use litehtml's replaced-element layout with the canvas's intrinsic aspect ratio.
class CanvasElement final : public litehtml::el_image {
    float dimension(const char* key,int fallback){
        auto s=get_attr(key);
        if(!s)return (float)fallback;
        char* end=nullptr;
        long value=std::strtol(s,&end,10);
        if(end==s||value<0||value>2147483647)return (float)fallback;
        while(*end&&std::isspace((unsigned char)*end))++end;
        return *end?(float)fallback:(float)value;
    }
public:
    using el_image::el_image;
    void parse_attributes() override {
        // The width and height attributes size the bitmap, not the CSS box.
        m_src=std::string("lb-canvas:")+get_attr("data-lb","0");
    }
    void get_content_size(litehtml::size& size,float) override {
        size={dimension("width",300),dimension("height",150)};
    }
};
