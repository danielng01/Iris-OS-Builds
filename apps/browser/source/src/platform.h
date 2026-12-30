#pragma once
#ifndef UNICODE
#define UNICODE
#define _UNICODE
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <string>
#include <memory>
#include <atomic>
#include <algorithm>
#include <vector>
#include <cmath>
using Str=std::string;
using Wide=std::wstring;
inline Wide wide(const Str& s){
    int len=MultiByteToWideChar(CP_UTF8,0,s.data(),(int)s.size(),nullptr,0);
    Wide out(len,0);if(len)MultiByteToWideChar(CP_UTF8,0,s.data(),(int)s.size(),out.data(),len);return out;
}
inline Str utf8(const Wide& s){
    int len=WideCharToMultiByte(CP_UTF8,0,s.data(),(int)s.size(),nullptr,0,nullptr,nullptr);
    Str out(len,0);if(len)WideCharToMultiByte(CP_UTF8,0,s.data(),(int)s.size(),out.data(),len,nullptr,nullptr);return out;
}
inline bool starts(const Wide& s,const wchar_t* p){return !_wcsnicmp(s.c_str(),p,wcslen(p));}
inline bool local(const Wide& u){return starts(u,L"file:///");}
inline bool remote(const Wide& u){return starts(u,L"https://")||starts(u,L"http://");}
Wide address(Wide s);
Wide combine(const Wide& base,const Wide& ref);
bool allowed(const Wide& page,const Wide& target,bool fetch=false);
enum Kind { Main,Style,ImageFile,JavaScript,Fetch };
struct Request{
    Kind kind;
    Wide url;
    Str id;
    int generation;
};
struct Response {
    Request request;
    Wide url;
    Str bytes,problem;
    DWORD status=0;
};
Response readResource(Request r,const std::atomic<int>& generation);
std::shared_ptr<void> decodeImage(const Str&,size_t& total);
