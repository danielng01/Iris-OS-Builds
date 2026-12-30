#pragma once
#include <sstream>
#include <cmath>
#include <vector>
#include <map>
#include <array>

// Row-major CSS matrix components [a,b,c,d,e,f] plus inherited opacity.
struct PaintTransform {
    float a=1,b=0,c=0,d=1,e=0,f=0,alpha=1;
    PaintTransform child(const PaintTransform& k)const{
        return {a*k.a+c*k.b,b*k.a+d*k.b,a*k.c+c*k.d,b*k.c+d*k.d,
                a*k.e+c*k.f+e,b*k.e+d*k.f+f,alpha*k.alpha};
    }
};
class PageEffects {
    std::map<std::string,std::array<float,15>> elements;
    std::vector<PaintTransform> stack;
public:
    PaintTransform current;
    bool empty()const{return elements.empty();}
    void update(const std::string& msg){
        std::istringstream input(msg);
        std::string id;
        input>>id;
        if(input.eof()){elements.erase(id);return;}
        std::array<float,15> v{};
        for(auto& x:v)if(!(input>>x)||!std::isfinite(x)||std::abs(x)>1000000)return;
        if(v[0]==1&&v[1]==1&&v[2]==0&&v[3]==0&&v[4]==1&&v[5]==0&&v[6]==0&&
           v[7]==0&&v[8]==0&&v[9]==0&&v[10]==0)elements.erase(id);
        else if(elements.size()<8500||elements.count(id))elements[id]=v;
    }
    bool push(const char* id,const litehtml::position& box){
        if(!id)return false;
        auto found=elements.find(id);
        if(found==elements.end())return false;
        auto& v=found->second;
        float x=box.x+box.width*v[11]+v[12],y=box.y+box.height*v[13]+v[14];
        PaintTransform local{v[1],v[2],v[3],v[4],
            v[5]+v[7]*box.width+v[9]*box.height+x-v[1]*x-v[3]*y,
            v[6]+v[8]*box.width+v[10]*box.height+y-v[2]*x-v[4]*y,v[0]};
        stack.push_back(current);current=current.child(local);
        return true;
    }
    void pop(){current=stack.back();stack.pop_back();}
};
