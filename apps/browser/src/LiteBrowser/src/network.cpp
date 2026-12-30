#include "platform.h"
#include <shlwapi.h>
#include <winhttp.h>
#include <stdexcept>
using namespace std;
namespace {
Str encode(const Wide& w){
    const char* hex="0123456789ABCDEF";Str out;
    for(unsigned char c:utf8(w)){
        if(isalnum(c)||c=='-'||c=='_'||c=='.'||c=='~')out+=c;
        else {out+='%';out+=hex[c>>4];out+=hex[c&15];}
    }
    return out;
}
Wide pathOf(const Wide& url){
    wchar_t file[4096];DWORD n=4096;
    if(!local(url)||FAILED(PathCreateFromUrlW(url.substr(0,url.find_first_of(L"?#")).c_str(),file,&n,0)))return {};
    wchar_t full[4096];DWORD len=GetFullPathNameW(file,4096,full,nullptr);
    if(!len||len>=4096||!iswalpha(full[0])||full[1]!=':'||full[2]!='\\'||wcschr(full+2,L':'))return {};
    return full;
}
struct Url{
    Wide domain,path;INTERNET_PORT port=0;bool tls=false;
    explicit Url(Wide s){
        if(!remote(s)||s.find_first_of(L"\\\r\n\t")!=Wide::npos||s.size()>8192||s.find(wchar_t(0))!=Wide::npos)return;
        s=s.substr(0,s.find(L'#'));
        URL_COMPONENTS c{};c.dwStructSize=sizeof(c);
        c.dwHostNameLength=c.dwUrlPathLength=c.dwExtraInfoLength=c.dwUserNameLength=c.dwPasswordLength=(DWORD)-1;
        if(!WinHttpCrackUrl(s.c_str(),0,0,&c)||c.dwUserNameLength||c.dwPasswordLength||!c.dwHostNameLength)return;
        domain.assign(c.lpszHostName,c.dwHostNameLength);port=c.nPort;tls=c.nScheme==INTERNET_SCHEME_HTTPS;
        path=c.dwUrlPathLength?Wide(c.lpszUrlPath,c.dwUrlPathLength):L"/";
        if(c.dwExtraInfoLength)path.append(c.lpszExtraInfo,c.dwExtraInfoLength);
    }
};
struct Http{
    HINTERNET h;
    explicit Http(HINTERNET x):h(x){if(!h)throw runtime_error("WinHTTP "+to_string(GetLastError()));}
    ~Http(){WinHttpCloseHandle(h);}
};
void check(BOOL ok){if(!ok)throw runtime_error("WinHTTP "+to_string(GetLastError()));}
}
Wide address(Wide s){
    auto start=s.find_first_not_of(L" \t\r\n\"");
    if(start==Wide::npos)return L"about:home";
    s=s.substr(start,s.find_last_not_of(L" \t\r\n\"")-start+1);
    if(s.size()>8192)return {};
    if(s==L"about:home"||s==L"about:blank"||remote(s)||local(s))return s;
    if((s.size()>2&&s[1]==':')||(!PathIsURLW(s.c_str())&&!starts(s,L"\\\\")&&PathFileExistsW(s.c_str()))){
        wchar_t full[4096],url[8192];DWORD n=8192;
        DWORD len=GetFullPathNameW(s.c_str(),4096,full,nullptr);
        if(len&&len<4096&&SUCCEEDED(UrlCreateFromPathW(full,url,&n,0)))return url;
        return {};
    }
    if(s.find(L' ')==Wide::npos){
        if(starts(s,L"localhost")||starts(s,L"127.0.0.1")||starts(s,L"[::1]"))return L"http://"+s;
        if(s.find(L'.')!=Wide::npos&&s.find(L"://")==Wide::npos)return L"https://"+s;
    }
    return L"https://lite.duckduckgo.com/lite/?q="+wide(encode(s));
}
Wide combine(const Wide& base,const Wide& ref){
    if(ref.size()>8192||ref.find(wchar_t(0))!=Wide::npos)return {};
    if(remote(ref)||local(ref))return ref;
    if(!remote(base)&&!local(base))return {};
    wchar_t buf[8192];DWORD n=8192;
    if(FAILED(UrlCombineW(base.c_str(),ref.c_str(),buf,&n,URL_ESCAPE_SPACES_ONLY)))return {};
    return buf;
}
bool allowed(const Wide& page,const Wide& target,bool fetch){
    if(target.empty()||target.size()>8192||target.find(wchar_t(0))!=Wide::npos)return false;
    if(local(target)){
        if(!local(page)||fetch)return false;
        auto src=pathOf(page),dst=pathOf(target);auto i=src.rfind(L'\\');
        if(i==Wide::npos||dst.empty()||_wcsnicmp(src.c_str(),dst.c_str(),i+1))return false;
        for(auto j=i+1;j<dst.size();++j)if(dst[j]==L'\\'&&(GetFileAttributesW(dst.substr(0,j).c_str())&FILE_ATTRIBUTE_REPARSE_POINT))return false;
        return !(GetFileAttributesW(dst.c_str())&FILE_ATTRIBUTE_REPARSE_POINT);
    }
    Url to(target);if(to.domain.empty()||!remote(target))return false;
    if(!fetch)return !starts(page,L"https:")||to.tls;
    Url from(page);return from.tls==to.tls&&from.port==to.port&&!_wcsicmp(from.domain.c_str(),to.domain.c_str());
}
Response readResource(Request r,const atomic<int>& generation){
    Response res{r,r.url};
    size_t maxBytes=r.kind==Main?1200000:r.kind==ImageFile?2000000:r.kind==Style?360000:750000;
    try{
        if(local(r.url)){
            Wide path=pathOf(r.url);
            if(path.empty())throw runtime_error("Invalid local path");
            unique_ptr<void,decltype(&CloseHandle)> f(CreateFileW(path.c_str(),GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr),CloseHandle);
            if(f.get()==INVALID_HANDLE_VALUE){f.release();throw runtime_error("File not found");}
            LARGE_INTEGER n{};DWORD got=0;
            if(GetFileType(f.get())!=FILE_TYPE_DISK||!GetFileSizeEx(f.get(),&n)||n.QuadPart<0||n.QuadPart>(LONGLONG)maxBytes)throw runtime_error("Unsupported file or size limit");
            res.bytes.resize((size_t)n.QuadPart);
            if(!ReadFile(f.get(),res.bytes.data(),(DWORD)n.QuadPart,&got,nullptr)||got!=n.QuadPart)throw runtime_error("Read failed");
            res.status=200;return res;
        }
        Http session(WinHttpOpen(L"LiteBrowser/1.0",WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY,nullptr,nullptr,0));
        WinHttpSetTimeouts(session.h,5000,6500,6000,8000);
        ULONGLONG until=GetTickCount64()+20000;
        for(int hops=0;hops<7;hops++){
            if(generation!=r.generation||GetTickCount64()>until)throw runtime_error("Cancelled or timed out");
            Url u(res.url);if(u.domain.empty())throw runtime_error("Unsupported URL");
            Http conn(WinHttpConnect(session.h,u.domain.c_str(),u.port,0));
            Http req(WinHttpOpenRequest(conn.h,L"GET",u.path.c_str(),nullptr,nullptr,nullptr,u.tls?WINHTTP_FLAG_SECURE:0));
            DWORD disable=WINHTTP_DISABLE_REDIRECTS|WINHTTP_DISABLE_COOKIES|WINHTTP_DISABLE_AUTHENTICATION;
            check(WinHttpSetOption(req.h,WINHTTP_OPTION_DISABLE_FEATURE,&disable,sizeof(disable)));
            DWORD decomp=WINHTTP_DECOMPRESSION_FLAG_GZIP|WINHTTP_DECOMPRESSION_FLAG_DEFLATE;
            WinHttpSetOption(req.h,WINHTTP_OPTION_DECOMPRESSION,&decomp,sizeof(decomp));
            check(WinHttpSendRequest(req.h,nullptr,0,nullptr,0,0,0));check(WinHttpReceiveResponse(req.h,nullptr));
            DWORD n=sizeof(res.status);
            check(WinHttpQueryHeaders(req.h,WINHTTP_QUERY_STATUS_CODE|WINHTTP_QUERY_FLAG_NUMBER,nullptr,&res.status,&n,nullptr));
            if(res.status>=300&&res.status<400){
                wchar_t next[8192];n=sizeof(next);
                check(WinHttpQueryHeaders(req.h,WINHTTP_QUERY_LOCATION,nullptr,next,&n,nullptr));
                Wide v=combine(res.url,next);
                if(!remote(v)||!allowed(res.url,v,r.kind==Fetch))throw runtime_error("Blocked redirect");
                res.url=v;continue;
            }
            if(r.kind!=Fetch&&r.kind!=Main&&res.status>=400)throw runtime_error("HTTP "+to_string(res.status));
            char buf[16384];
            for(;;){
                if(generation!=r.generation||GetTickCount64()>until)throw runtime_error("Cancelled or timed out");
                check(WinHttpReadData(req.h,buf,sizeof(buf),&n));if(!n)break;
                if(res.bytes.size()+n>maxBytes)throw runtime_error("Resource exceeds size limit");
                res.bytes.append(buf,n);
            }
            return res;
        }
        throw runtime_error("Too many redirects");
    }catch(const exception& e){res.status=0;res.bytes.clear();res.problem=e.what();return res;}
}
