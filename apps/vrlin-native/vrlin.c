/* Vrlin Desktop - native Unicode Win32 C, no webview or PHP runtime. */
#define UNICODE
#define _UNICODE
#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0601
#include <windows.h>
#include <commctrl.h>
#include <commdlg.h>
#include <winhttp.h>
#include <shellapi.h>
#include <wchar.h>
#include <stdint.h>
#include <stdarg.h>
#include <limits.h>
#include "json.h"

#define HOST L"vrlin.co"
#define ORIGIN L"https://vrlin.co"
#define API_PATH L"/?api="
#define LIMIT_RESPONSE (32u*1024u*1024u)
#define LIMIT_UPLOAD (64u*1024u*1024u)
#define WM_RESULT (WM_APP+10)
#define ARR(a) (sizeof(a)/sizeof((a)[0]))
#define WID(n) ((HMENU)(INT_PTR)(n))
#define minint(a,b) ((a)<(b)?(a):(b))
#define maxint(a,b) ((a)>(b)?(a):(b))

enum {
 C_HOME=101,C_ME,C_LOGIN,C_REFRESH,C_NEW,C_PREV,C_NEXT,C_JUMP,C_PAGE,
 C_LIST,C_DETAIL,C_COMMENTS,C_COMMENT,C_SEND,C_LIKE,C_AUTHOR,C_EDIT,
 C_DELETE,C_MEDIA,C_LINK,C_DEL_COMMENT,C_FOLLOW,C_SCHEDULED,C_FOLLOWERS,
 C_FOLLOWING,C_REMOVE,C_THEME,C_AVATAR,C_DICE,C_PROFILE,C_SHARE,C_CANVAS,
 C_QUIT,C_WEB,C_POST_ID,C_AVATAR_URL
};
enum { FEED, SCHEDULED, FOLLOWERS, FOLLOWING, SINGLE };
enum {
 A_ME=1,A_LOGIN,A_LOGOUT,A_POSTS,A_SCHEDULED,A_USER,A_FOLLOWSTATUS,A_VECTOR,
 A_LIKE,A_COMMENT,A_DELETE_COMMENT,A_EDIT,A_DELETE,A_ADD,A_CANVAS,
 A_FOLLOW,A_UNFOLLOW,A_FOLLOWERS,A_FOLLOWING,A_REMOVE,A_THEME,A_AVATAR,
 A_SINGLE,A_IMPRESSION
};

typedef struct { char *data; size_t len,cap; int failed; } Bytes;
static void badd(Bytes *b,const void *p,size_t n){
    if(b->failed||n>SIZE_MAX-b->len-1){b->failed=1;return;}
    if(b->len+n+1>b->cap){
        size_t cap=b->cap?b->cap:256;
        while(cap<b->len+n+1){if(cap>SIZE_MAX/2){b->failed=1;return;}cap*=2;}
        char *q=(char*)realloc(b->data,cap);if(!q){b->failed=1;return;}b->data=q;b->cap=cap;
    }
    if(n)memcpy(b->data+b->len,p,n);
    b->len+=n;b->data[b->len]=0;
}
static void bs(Bytes *b,const char*s){if(s)badd(b,s,strlen(s));else b->failed=1;}
static void bf(Bytes*b){free(b->data);memset(b,0,sizeof *b);}
static char *dupstr(const char *s){if(!s)s="";size_t n=strlen(s)+1;char*p=(char*)malloc(n);if(p)memcpy(p,s,n);return p;}
static wchar_t *wide(const char *s){
    if(!s)s="";
    int n=MultiByteToWideChar(CP_UTF8,0,s,-1,NULL,0);if(n<=0)return NULL;
    wchar_t *w=(wchar_t*)calloc((size_t)n,sizeof *w);if(w)MultiByteToWideChar(CP_UTF8,0,s,-1,w,n);return w;
}
static char *utf8(const wchar_t*w){
    if(!w)w=L"";
    int n=WideCharToMultiByte(CP_UTF8,0,w,-1,NULL,0,NULL,NULL);if(n<=0)return NULL;
    char *s=(char*)malloc((size_t)n);if(s)WideCharToMultiByte(CP_UTF8,0,w,-1,s,n,NULL,NULL);return s;
}
static wchar_t *get_window_text(HWND h){
    int n=GetWindowTextLengthW(h);wchar_t *w=(wchar_t*)calloc((size_t)n+1,sizeof *w);if(w)GetWindowTextW(h,w,n+1);return w;
}
static char *getu(HWND h){wchar_t*w=get_window_text(h);char*s=utf8(w);free(w);return s;}
static void fmtw(wchar_t *dst,size_t cap,const wchar_t *fmt,...){
    va_list a;va_start(a,fmt);vswprintf(dst,cap,fmt,a);va_end(a);dst[cap-1]=0;
}
static void setu(HWND h,const char *s){wchar_t*w=wide(s);if(w){SetWindowTextW(h,w);free(w);}}
static void message(HWND h,const wchar_t *s){MessageBoxW(h,s,L"Vrlin",MB_OK|MB_ICONINFORMATION);}
static void error(HWND h,const wchar_t *s){MessageBoxW(h,s,L"Vrlin",MB_OK|MB_ICONERROR);}
static int confirm(HWND h,const wchar_t*s){return MessageBoxW(h,s,L"Vrlin",MB_YESNO|MB_ICONQUESTION)==IDYES;}
/* The PHP feed uses esc(). Decode HTML entities once, then display as native text. */
static char *unescape_html(char *s){
    if(!s)return dupstr("");
    char *r=s,*w=s;
    while(*r){
        if(*r=='&'){
            char *end=strchr(r,';');
            if(end&&end-r<=15){
                size_t n=(size_t)(end-r+1);unsigned cp=0;int matched=1;
                if(n==5&&!memcmp(r,"&amp;",5))cp='&';
                else if(n==4&&!memcmp(r,"&lt;",4))cp='<';
                else if(n==4&&!memcmp(r,"&gt;",4))cp='>';
                else if(n==6&&!memcmp(r,"&quot;",6))cp='"';
                else if(n==6&&!memcmp(r,"&apos;",6))cp=39;
                else if(n==6&&!memcmp(r,"&nbsp;",6))cp=160;
                else if(r[1]=='#'){
                    char *last;int base=(r[2]=='x'||r[2]=='X')?16:10;
                    unsigned long val=strtoul(r+(base==16?3:2),&last,base);
                    if(last!=end||val==0||val>0x10ffff)matched=0;else cp=(unsigned)val;
                }else matched=0;
                if(matched){w+=jutf(w,cp);r=end+1;continue;}
            }
        }
        *w++=*r++;
    }
    *w=0;return s;
}
static char *field(const Json*j,int i,const char*k){return jstr(j,jget(j,i,k));}
static char *displayfield(const Json*j,int i,const char*k){return unescape_html(field(j,i,k));}
static long long num(const Json*j,int i,const char*k){return jint(j,jget(j,i,k));}
static void append_line(Bytes*b,const char*s){bs(b,s);bs(b,"\r\n");}
static void enc(Bytes*b,const char*s){
    static const char hex[]="0123456789ABCDEF";
    if(!s){b->failed=1;return;}
    for(const unsigned char*p=(const unsigned char*)s;*p;p++){
        unsigned char c=*p;
        if((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='-'||c=='_'||c=='.'||c=='~')badd(b,p,1);
        else{char z[3]={'%',hex[c>>4],hex[c&15]};badd(b,z,3);}
    }
}

typedef struct {
    int task,post,n;char action[40];char *keys[10],*values[10];
    wchar_t file[MAX_PATH];char file_key[24];long long context;
    HWND hwnd;DWORD status,winerr;unsigned long long ms;
    char local_error[128];Bytes response;
} Request;

static HINTERNET session=NULL;
static void request_free(Request*r){
    if(!r)return;
    for(int i=0;i<r->n;i++){
        if(r->values[i]&&!strcmp(r->keys[i],"password"))SecureZeroMemory(r->values[i],strlen(r->values[i]));
        free(r->keys[i]);free(r->values[i]);
    }
    bf(&r->response);free(r);
}
static Request *request(int task,const char *action,int post){
    Request*r=(Request*)calloc(1,sizeof *r);if(r){r->task=task;r->post=post;snprintf(r->action,sizeof r->action,"%s",action);}return r;
}
static void param(Request*r,const char*k,const char*v){
    if(!r||r->n>=(int)ARR(r->keys))return;
    char *a=dupstr(k),*b=dupstr(v);if(!a||!b){free(a);free(b);snprintf(r->local_error,sizeof r->local_error,"Out of memory");return;}
    r->keys[r->n]=a;r->values[r->n++]=b;
}
static void number(Request*r,const char*k,long long v){char b[32];snprintf(b,sizeof b,"%lld",v);param(r,k,b);}
static void setfile(Request*r,const wchar_t *path,const char *key){
    if(!r||!path||!*path)return;
    wcsncpy(r->file,path,ARR(r->file)-1);snprintf(r->file_key,sizeof r->file_key,"%s",key);
}
static Bytes form(Request*r){
    Bytes b={0};
    for(int i=0;i<r->n;i++){if(i)bs(&b,"&");enc(&b,r->keys[i]);bs(&b,"=");enc(&b,r->values[i]);}
    return b;
}
static int multipart(Request*r,Bytes*b,wchar_t *header,size_t cap){
    char boundary[96];snprintf(boundary,sizeof boundary,"VrlinNative%lu%llu%p",(unsigned long)GetCurrentProcessId(),(unsigned long long)GetTickCount64(),(void*)r);
    fmtw(header,cap,L"Content-Type: multipart/form-data; boundary=%hs\r\n",boundary);
    for(int i=0;i<r->n;i++){
        bs(b,"--");bs(b,boundary);bs(b,"\r\nContent-Disposition: form-data; name=\"");bs(b,r->keys[i]);bs(b,"\"\r\n\r\n");bs(b,r->values[i]);bs(b,"\r\n");
    }
    const wchar_t*name=wcsrchr(r->file,L'\\');name=name?name+1:r->file;
    char*fn=utf8(name);if(!fn){strcpy(r->local_error,"Filename conversion failed");return 0;}
    for(char*p=fn;*p;p++)if((unsigned char)*p<32||*p=='"'||*p=='\\'||*p=='/'||(unsigned char)*p>=127)*p='_';
    HANDLE f=CreateFileW(r->file,GENERIC_READ,FILE_SHARE_READ,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
    LARGE_INTEGER size;
    if(f==INVALID_HANDLE_VALUE){free(fn);strcpy(r->local_error,"Cannot open selected attachment");return 0;}
    if(!GetFileSizeEx(f,&size)||size.QuadPart<0||size.QuadPart>LIMIT_UPLOAD){CloseHandle(f);free(fn);strcpy(r->local_error,"Attachment exceeds 64 MiB limit");return 0;}
    bs(b,"--");bs(b,boundary);bs(b,"\r\nContent-Disposition: form-data; name=\"");bs(b,r->file_key);bs(b,"\"; filename=\"");bs(b,fn);bs(b,"\"\r\nContent-Type: application/octet-stream\r\n\r\n");free(fn);
    char buf[65536];DWORD got;
    for(;;){
        if(!ReadFile(f,buf,sizeof buf,&got,NULL)){CloseHandle(f);strcpy(r->local_error,"Attachment read failed");return 0;}
        if(!got)break;badd(b,buf,got);if(b->failed||b->len>LIMIT_UPLOAD+1048576u){CloseHandle(f);strcpy(r->local_error,"Attachment too large or out of memory");return 0;}
    }
    CloseHandle(f);bs(b,"\r\n--");bs(b,boundary);bs(b,"--\r\n");return !b->failed;
}

static DWORD WINAPI network(LPVOID arg){
    Request*r=(Request*)arg;unsigned long long start=GetTickCount64();
    HINTERNET conn=NULL,h=NULL;Bytes q={0},body={0},path={0};wchar_t*url=NULL;
    wchar_t header[256]=L"Content-Type: application/x-www-form-urlencoded\r\n";
    DWORD redirect=WINHTTP_OPTION_REDIRECT_POLICY_NEVER;
    if(r->local_error[0])goto done;
    q=form(r);bs(&path,"/?api=");bs(&path,r->action);
    if(!r->post&&q.len){bs(&path,"&");badd(&path,q.data,q.len);}
    if(q.failed||path.failed){strcpy(r->local_error,"Out of memory");goto done;}
    if(r->post){
        if(*r->file){if(!multipart(r,&body,header,ARR(header)))goto done;}
        else{body=q;memset(&q,0,sizeof q);}
    }
    if(!session){strcpy(r->local_error,"WinHTTP session is unavailable");goto done;}
    url=wide(path.data);if(!url){strcpy(r->local_error,"URL conversion failed");goto done;}
    conn=WinHttpConnect(session,HOST,INTERNET_DEFAULT_HTTPS_PORT,0);if(!conn){r->winerr=GetLastError();goto done;}
    h=WinHttpOpenRequest(conn,r->post?L"POST":L"GET",url,NULL,WINHTTP_NO_REFERER,WINHTTP_DEFAULT_ACCEPT_TYPES,WINHTTP_FLAG_SECURE);
    if(!h){r->winerr=GetLastError();goto done;}
    if(!WinHttpSetOption(h,WINHTTP_OPTION_REDIRECT_POLICY,&redirect,sizeof redirect)){r->winerr=GetLastError();goto done;}
    if(body.failed||body.len>MAXDWORD){strcpy(r->local_error,"Request is too large");goto done;}
    if(!WinHttpSendRequest(h,r->post?header:WINHTTP_NO_ADDITIONAL_HEADERS,r->post?(DWORD)-1:0,body.len?body.data:WINHTTP_NO_REQUEST_DATA,(DWORD)body.len,(DWORD)body.len,0)||
       !WinHttpReceiveResponse(h,NULL)){r->winerr=GetLastError();goto done;}
    DWORD size=sizeof r->status;
    if(!WinHttpQueryHeaders(h,WINHTTP_QUERY_STATUS_CODE|WINHTTP_QUERY_FLAG_NUMBER,WINHTTP_HEADER_NAME_BY_INDEX,&r->status,&size,WINHTTP_NO_HEADER_INDEX)){r->winerr=GetLastError();goto done;}
    for(;;){
        char b[32768];DWORD n=0;
        if(!WinHttpReadData(h,b,sizeof b,&n)){r->winerr=GetLastError();break;}
        if(!n)break;
        if(r->response.len+n>LIMIT_RESPONSE){strcpy(r->local_error,"Response exceeds 32 MiB");break;}
        badd(&r->response,b,n);if(r->response.failed){strcpy(r->local_error,"Out of memory");break;}
    }
done:
    if(h)WinHttpCloseHandle(h);if(conn)WinHttpCloseHandle(conn);
    if(q.data)SecureZeroMemory(q.data,q.len);if(body.data)SecureZeroMemory(body.data,body.len);
    bf(&q);bf(&body);bf(&path);free(url);r->ms=GetTickCount64()-start;
    if(!PostMessageW(r->hwnd,WM_RESULT,0,(LPARAM)r))request_free(r);
    return 0;
}

/* Model and UI. Each JSON document is retained while its rows are displayed. */
typedef struct {
    HWND h,title,who,context,status,list,detail,comments,comment,send,like,author,edit,del,media,link,delComment,prev,next,page,jump,login,follow,remove;
    HWND home,me,refresh,newpost,scheduled,followers,following,theme;
    HFONT font,heading;HBRUSH bg,field;int dark,busy,mode,pageNo,pages,followingFlag,followKnown;
    long long uid,profile,selectedId,singleId;char *username,*profileName,*avatar;
    Json data;int array,selected,detailToken;int *rowTokens,*commentTokens;int rows,commentCount;
} App;
static App g;
static HINSTANCE inst;
static void layout(void);static void update_buttons(void);static void fill_list(void);static void show_selection(void);
static void refresh(void);static void load_feed(int page);static void open_profile(long long id);static void handle_command(int id);
static void apply_theme(void);
static HWND make(const wchar_t*cls,const wchar_t*text,DWORD style,DWORD ex,int id){
    HWND w=CreateWindowExW(ex,cls,text,WS_CHILD|WS_VISIBLE|style,0,0,1,1,g.h,WID(id),inst,NULL);
    if(w)SendMessageW(w,WM_SETFONT,(WPARAM)g.font,TRUE);return w;
}
static HWND button(const wchar_t*t,int id){return make(L"BUTTON",t,WS_TABSTOP|BS_PUSHBUTTON,0,id);}
static void status(const wchar_t*s){SetWindowTextW(g.status,s);}
static void update_title(void){
    wchar_t b[256];wchar_t*u=wide(g.username);
    fmtw(b,ARR(b),L"%ls",g.uid&&u&&*u?u:L"Guest");free(u);SetWindowTextW(g.who,b);
    wchar_t*p=wide(g.profileName);
    if(g.mode==SCHEDULED)fmtw(b,ARR(b),L"Scheduled posts");
    else if(g.mode==FOLLOWERS)fmtw(b,ARR(b),L"Followers");
    else if(g.mode==FOLLOWING)fmtw(b,ARR(b),L"Following");
    else if(g.mode==SINGLE)fmtw(b,ARR(b),L"Post #%lld",g.singleId);
    else if(g.profile)fmtw(b,ARR(b),L"Profile: %ls  |  #%lld",p&&*p?p:L"User",g.profile);
    else fmtw(b,ARR(b),L"Newsfeed");
    free(p);SetWindowTextW(g.context,b);
    SetWindowTextW(g.login,g.uid?L"Log out":L"Log in");
    fmtw(b,ARR(b),L"%d",g.pageNo);SetWindowTextW(g.page,b);
    SetWindowTextW(g.jump,L"Go");
}
static void launch(Request*r){
    if(!r){error(g.h,L"Out of memory.");return;}
    if(g.busy){request_free(r);return;}
    r->hwnd=g.h;g.busy=1;wchar_t buf[100];fmtw(buf,ARR(buf),L"Connecting to Vrlin: %hs...",r->action);status(buf);update_buttons();
    HANDLE th=CreateThread(NULL,0,network,r,0,NULL);
    if(th)CloseHandle(th);else{g.busy=0;request_free(r);status(L"Cannot start network thread");update_buttons();}
}
static int selected_token(void){return g.selected>=0&&g.selected<g.rows?g.rowTokens[g.selected]:-1;}
static int is_people(void){return g.mode==FOLLOWERS||g.mode==FOLLOWING;}
static long long selected_post(void){return is_people()?0:num(&g.data,selected_token(),"id");}
static long long selected_owner(void){int t=selected_token();return is_people()?num(&g.data,t,"id"):num(&g.data,t,"user_id");}
static void load_feed(int page){
    if(page<1)page=1;
    Request*r=request(A_POSTS,"get_posts",0);number(r,"viewer",g.uid);number(r,"user",g.profile);number(r,"page",page);
    if(r)r->context=page;launch(r);
}
static void load_single(long long id){
    Request*r=request(A_SINGLE,"get_post",0);number(r,"viewer",g.uid);number(r,"post_id",id);if(r)r->context=id;launch(r);
}
static void refresh(void){
    if(g.mode==SCHEDULED)launch(request(A_SCHEDULED,"get_scheduled_posts",0));
    else if(g.mode==FOLLOWERS)launch(request(A_FOLLOWERS,"get_followers",0));
    else if(g.mode==FOLLOWING)launch(request(A_FOLLOWING,"get_following",0));
    else if(g.mode==SINGLE)load_single(g.singleId);
    else load_feed(g.pageNo);
}
static void open_profile(long long id){
    if(id<=0||g.busy)return;
    Request*r=request(A_USER,"get_user",0);number(r,"user_id",id);if(r)r->context=id;launch(r);
}
static void follow_status(void){
    Request*r=request(A_FOLLOWSTATUS,"is_following",0);number(r,"check_id",g.profile);launch(r);
}
static void do_mutation(int task,const char *action,const char*k,long long id){
    Request*r=request(task,action,1);if(k)number(r,k,id);launch(r);
}
static void set_model(Json*j,int mode,int array){
    jfree(&g.data);g.data=*j;memset(j,0,sizeof *j);g.mode=mode;g.array=array;
    fill_list();update_title();update_buttons();
}
static void final_status(Request*r,const Json*j){
    wchar_t b[256];char *t=field(j,0,"php_execution_time");wchar_t*w=wide(t);
    fmtw(b,ARR(b),L"%d item%ls  |  Page %d / %d  |  HTTP %lu  |  %llu ms%ls%ls",
        g.rows,g.rows==1?L"":L"s",g.pageNo,g.pages,(unsigned long)r->status,r->ms,
        w&&*w?L"  |  Server: ":L"",w&&*w?w:L"");
    status(b);free(t);free(w);
}
static void completed(Request*r){
    g.busy=0;Json j={0};
    if(r->local_error[0]||r->winerr||r->status<200||r->status>=300||!r->response.data||!jparse(&j,r->response.data)){
        wchar_t b[240];
        if(r->local_error[0])fmtw(b,ARR(b),L"%hs",r->local_error);
        else if(r->winerr)fmtw(b,ARR(b),L"WinHTTP error %lu. Check Internet connection and TLS.",(unsigned long)r->winerr);
        else if(r->status==429)fmtw(b,ARR(b),L"Rate limit reached. Wait a minute before refreshing.");
        else fmtw(b,ARR(b),L"HTTP %lu: expected a successful JSON response.",(unsigned long)r->status);
        status(b);error(g.h,b);goto done;
    }
    int err=jget(&j,0,"error");
    if(err>=0){char*s=jstr(&j,err);wchar_t*w=wide(s);status(w?w:L"API error");error(g.h,w?w:L"API error");free(s);free(w);goto done;}
    switch(r->task){
    case A_ME:
        g.uid=num(&j,0,"id");free(g.username);g.username=field(&j,0,"username");
        free(g.avatar);g.avatar=field(&j,0,"avatar");
        if(g.uid){char *t=field(&j,0,"theme");g.dark=t&&!strcmp(t,"dark");free(t);apply_theme();}
        g.mode=FEED;g.profile=0;g.pageNo=1;g.selectedId=0;update_title();load_feed(1);break;
    case A_LOGIN:
        if(!jbool(&j,jget(&j,0,"success"))){error(g.h,L"Login failed.");break;}
        launch(request(A_ME,"me",0));break;
    case A_LOGOUT:
        if(!jbool(&j,jget(&j,0,"success"))){error(g.h,L"Logout failed.");break;}
        WinHttpCloseHandle(session);session=WinHttpOpen(L"VrlinDesktop/1.0",WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,WINHTTP_NO_PROXY_NAME,WINHTTP_NO_PROXY_BYPASS,0);
        if(session)WinHttpSetTimeouts(session,10000,15000,30000,30000);
        g.uid=0;g.profile=0;g.selectedId=0;g.pageNo=1;g.mode=FEED;
        free(g.username);g.username=NULL;free(g.avatar);g.avatar=NULL;free(g.profileName);g.profileName=NULL;
        jfree(&g.data);g.array=-1;fill_list();update_title();load_feed(1);break;
    case A_POSTS:{
        int arr=jget(&j,0,"posts");if(!jvalid(&j,arr)||j.t[arr].type!=J_ARR){error(g.h,L"API did not return posts.");break;}
        g.pageNo=maxint(1,(int)num(&j,0,"page"));g.pages=maxint(1,(int)num(&j,0,"pages"));
        char *serverTime=field(&j,0,"php_execution_time");
        set_model(&j,FEED,arr);
        if(g.profile&&g.profile!=g.uid&&g.uid&&!g.followKnown)follow_status();
        else if(g.profile&&!g.followKnown){g.followKnown=1;Request*q=request(A_VECTOR,"get_vector_count",0);number(q,"user_id",g.profile);launch(q);}
        else {wchar_t b[256];wchar_t *st=wide(serverTime);fmtw(b,ARR(b),L"%d posts  |  Page %d / %d  |  %llu ms%ls%ls",g.rows,g.pageNo,g.pages,r->ms,st&&*st?L"  |  Server: ":L"",st&&*st?st:L"");status(b);free(st);}
        free(serverTime);break;
    }
    case A_SCHEDULED:case A_FOLLOWERS:case A_FOLLOWING:
        if(j.t[0].type!=J_ARR){error(g.h,L"API did not return a list.");break;}
        g.profile=0;g.pages=g.pageNo=1;g.selectedId=0;
        set_model(&j,r->task==A_SCHEDULED?SCHEDULED:r->task==A_FOLLOWERS?FOLLOWERS:FOLLOWING,0);
        final_status(r,&j);break;
    case A_USER:
        if(num(&j,0,"id")<=0){error(g.h,L"User not found.");break;}
        g.profile=num(&j,0,"id");free(g.profileName);g.profileName=displayfield(&j,0,"username");g.followKnown=0;
        g.mode=FEED;g.pageNo=g.pages=1;g.selectedId=0;jfree(&g.data);g.array=-1;fill_list();update_title();load_feed(1);break;
    case A_FOLLOWSTATUS:
        g.followingFlag=jbool(&j,jget(&j,0,"following"));g.followKnown=1;
        {Request*q=request(A_VECTOR,"get_vector_count",0);number(q,"user_id",g.profile);launch(q);}break;
    case A_VECTOR:{
        wchar_t b[128];fmtw(b,ARR(b),L"Profile  |  %lld vectors  |  %d posts",num(&j,0,"vectors"),g.rows);status(b);break;
    }
    case A_SINGLE:{
        if(num(&j,0,"id")<=0){error(g.h,L"Post not found.");break;}
        int first_view=g.mode!=SINGLE||g.singleId!=num(&j,0,"id");
        g.mode=SINGLE;g.singleId=num(&j,0,"id");g.profile=0;g.pages=g.pageNo=1;g.selectedId=g.singleId;
        set_model(&j,SINGLE,-1);status(L"Post loaded.");
        if(first_view){Request*q=request(A_IMPRESSION,"add_impression",1);number(q,"post_id",g.singleId);launch(q);}break;
    }
    case A_FOLLOW:case A_UNFOLLOW:{
        char *note=field(&j,0,"message");
        int ok=jbool(&j,jget(&j,0,"success"))||(r->task==A_FOLLOW&&note&&!strcmp(note,"already_following"));
        free(note);if(!ok){error(g.h,L"Follow change was not confirmed.");break;}
        if(g.mode==FOLLOWING){refresh();break;}
        g.followKnown=0;follow_status();break;
    }
    case A_THEME:if(jbool(&j,jget(&j,0,"success")))status(L"Theme synchronized.");else error(g.h,L"Theme was not synchronized.");break;
    case A_AVATAR:if(jbool(&j,jget(&j,0,"success")))status(L"Avatar updated.");else error(g.h,L"Avatar was not updated.");break;
    case A_IMPRESSION:status(L"Post loaded.");break;
    case A_COMMENT:
        if(jbool(&j,jget(&j,0,"success")))SetWindowTextW(g.comment,L"");
        else {error(g.h,L"Comment was not saved.");break;}
        refresh();break;
    case A_LIKE:
        if(jget(&j,0,"liked")<0){error(g.h,L"Unexpected like response.");break;}refresh();break;
    case A_REMOVE:
        if(!jbool(&j,jget(&j,0,"ok"))){error(g.h,L"Could not remove follower.");break;}refresh();break;
    case A_DELETE:case A_DELETE_COMMENT:case A_EDIT:case A_ADD:case A_CANVAS:
        if(!jbool(&j,jget(&j,0,"success"))){error(g.h,L"API did not confirm the change.");break;}
        if(r->task==A_ADD||r->task==A_CANVAS){g.mode=FEED;g.profile=0;g.pageNo=g.pages=1;g.selectedId=0;jfree(&g.data);g.array=-1;fill_list();load_feed(1);}
        else if(r->task==A_DELETE&&g.mode==SINGLE){g.mode=FEED;g.profile=0;g.pageNo=g.pages=1;g.selectedId=0;jfree(&g.data);g.array=-1;fill_list();load_feed(1);}
        else refresh();break;
    }
done:
    jfree(&j);request_free(r);update_buttons();
}
static void list_text(int row,int col,const char*s){
    wchar_t*w=wide(s);if(!w)return;
    if(col==0){
        LVITEMW li={0};li.mask=LVIF_TEXT;li.iItem=row;li.pszText=w;ListView_InsertItem(g.list,&li);
    }else ListView_SetItemText(g.list,row,col,w);
    free(w);
}
static void fill_list(void){
    long long keep=g.selectedId;int select=0;
    g.selected=-1;g.rows=0;free(g.rowTokens);g.rowTokens=NULL;
    ListView_DeleteAllItems(g.list);
    LVCOLUMNW label={0};label.mask=LVCF_TEXT;label.pszText=is_people()?L"User":L"Author";ListView_SetColumn(g.list,0,&label);
    label.pszText=is_people()?L"User ID":L"Post";ListView_SetColumn(g.list,1,&label);
    int n=g.mode==SINGLE&&g.data.n?1:jcount(&g.data,g.array);
    if(n>0)g.rowTokens=(int*)calloc((size_t)n,sizeof(int));
    if(n>0&&!g.rowTokens){status(L"Out of memory");show_selection();return;}
    g.rows=n;SendMessageW(g.list,WM_SETREDRAW,FALSE,0);
    int p=g.mode==SINGLE?0:g.array+1;
    for(int i=0;i<n;i++){
        int t=p;g.rowTokens[i]=t;p=g.data.t[t].next;
        long long id=num(&g.data,t,"id");if(keep&&id==keep)select=i;
        char *name=displayfield(&g.data,t,"username");
        if(g.mode==SCHEDULED&&(!name||!*name)){free(name);name=dupstr(g.username);}
        char buf[64];snprintf(buf,sizeof buf,"%lld",id);
        list_text(i,0,name&&*name?name:buf);free(name);
        if(is_people()) {list_text(i,1,buf);list_text(i,2,"");list_text(i,3,"");}
        else {
            char *txt=displayfield(&g.data,t,"content");
            if(txt){for(char*q=txt;*q;q++)if(*q=='\n'||*q=='\r'||*q=='\t')*q=' ';}
            list_text(i,1,txt&&*txt?txt:"[Attachment / empty post]");free(txt);
            snprintf(buf,sizeof buf,"%lld",num(&g.data,t,"like_count"));list_text(i,2,buf);
            snprintf(buf,sizeof buf,"%d",jcount(&g.data,jget(&g.data,t,"comments")));list_text(i,3,buf);
        }
    }
    SendMessageW(g.list,WM_SETREDRAW,TRUE,0);InvalidateRect(g.list,NULL,TRUE);
    if(n){g.selected=select;ListView_SetItemState(g.list,select,LVIS_SELECTED|LVIS_FOCUSED,LVIS_SELECTED|LVIS_FOCUSED);ListView_EnsureVisible(g.list,select,FALSE);}
    show_selection();
}
static void show_selection(void){
    int t=selected_token();g.detailToken=t;
    SendMessageW(g.comments,LB_RESETCONTENT,0,0);
    free(g.commentTokens);g.commentTokens=NULL;g.commentCount=0;
    if(t<0){g.selectedId=0;SetWindowTextW(g.detail,g.rows?L"Select a post.":L"No items to display.");update_buttons();return;}
    g.selectedId=num(&g.data,t,"id");Bytes b={0};char *u=displayfield(&g.data,t,"username");
    if(g.mode==SCHEDULED&&(!u||!*u)){free(u);u=dupstr(g.username);}
    append_line(&b,u&&*u?u:"Vrlin");free(u);
    char line[120];
    if(is_people()){
        snprintf(line,sizeof line,"User #%lld",g.selectedId);append_line(&b,line);
        append_line(&b,"Open profile or remove from list.");
    }else{
        char *created=field(&g.data,t,"created_at");char *scheduled=field(&g.data,t,"scheduled_at");
        if(scheduled&&*scheduled&&g.mode==SCHEDULED){bs(&b,"Scheduled: ");append_line(&b,scheduled);}
        else append_line(&b,created?created:"");
        free(created);free(scheduled);
        snprintf(line,sizeof line,"Post #%lld  |  Likes: %lld  |  Views: %lld",g.selectedId,num(&g.data,t,"like_count"),num(&g.data,t,"impressions"));
        append_line(&b,line);bs(&b,"\r\n");
        char *content=displayfield(&g.data,t,"content");
        if(content){for(const char*p=content;*p;p++){if(*p=='\n'&&(p==content||p[-1]!='\r'))bs(&b,"\r");badd(&b,p,1);}free(content);}
        char *media=field(&g.data,t,"image"),*canvas=field(&g.data,t,"canvas_code");
        if(media&&*media){bs(&b,"\r\n\r\nAttachment: ");bs(&b,media);}
        if(canvas&&*canvas)bs(&b,"\r\n\r\nCanvas post: use Open media.");
        free(media);free(canvas);
        int a=jget(&g.data,t,"comments");int n=jcount(&g.data,a);
        if(n>0)g.commentTokens=(int*)calloc((size_t)n,sizeof(int));
        if(g.commentTokens){
            int c=a+1;for(int i=0;i<n;i++,c=g.data.t[c].next){
                Bytes text={0};char *name=displayfield(&g.data,c,"username"),*s=displayfield(&g.data,c,"text");
                bs(&text,name&&*name?name:"User");bs(&text,": ");bs(&text,s?s:"");free(name);free(s);
                wchar_t*w=wide(text.data);if(w){
                    for(wchar_t*p=w;*p;p++)if(*p=='\r'||*p=='\n')*p=' ';
                    LRESULT idx=SendMessageW(g.comments,LB_ADDSTRING,0,(LPARAM)w);if(idx>=0&&idx<n){g.commentTokens[idx]=c;g.commentCount++;}
                    free(w);
                }
                bf(&text);
            }
        }
    }
    setu(g.detail,b.data?b.data:"");SendMessageW(g.detail,EM_SETSEL,0,0);bf(&b);
    update_buttons();
}
static int chosen_comment(void){
    LRESULT i=SendMessageW(g.comments,LB_GETCURSEL,0,0);return i>=0&&i<g.commentCount?g.commentTokens[i]:-1;
}
static void update_buttons(void){
    if(!g.h||!g.login)return;
    int ready=!g.busy;int has=selected_token()>=0;int post=has&&!is_people();
    int logged=g.uid>0;int owner=logged&&post&&selected_owner()==g.uid;
    HWND all[]={g.home,g.me,g.login,g.refresh,g.newpost,g.scheduled,g.followers,g.following,g.theme,g.prev,g.next,g.page,g.jump,g.send,g.comment,g.like,g.author,g.edit,g.del,g.media,g.link,g.delComment,g.follow,g.remove};
    for(size_t i=0;i<ARR(all);i++)EnableWindow(all[i],ready);
    EnableWindow(g.me,ready&&logged);EnableWindow(g.newpost,ready&&logged);
    EnableWindow(g.scheduled,ready&&logged);EnableWindow(g.followers,ready&&logged);EnableWindow(g.following,ready&&logged);
    EnableWindow(g.prev,ready&&g.mode==FEED&&g.pageNo>1);EnableWindow(g.next,ready&&g.mode==FEED&&g.pageNo<g.pages);
    EnableWindow(g.page,ready&&g.mode==FEED);EnableWindow(g.jump,ready&&g.mode==FEED);
    EnableWindow(g.comment,ready&&logged&&post);EnableWindow(g.send,ready&&logged&&post);
    EnableWindow(g.like,ready&&logged&&post);EnableWindow(g.author,ready&&has&&selected_owner()>0);
    EnableWindow(g.edit,ready&&owner);EnableWindow(g.del,ready&&owner);
    EnableWindow(g.media,ready&&post);EnableWindow(g.link,ready&&post);
    EnableWindow(g.delComment,ready&&logged&&post&&num(&g.data,chosen_comment(),"user_id")==g.uid);
    EnableWindow(g.follow,ready&&g.mode==FEED&&g.profile>0&&g.profile!=g.uid&&logged&&g.followKnown);
    EnableWindow(g.remove,ready&&is_people()&&has&&logged);
    SetWindowTextW(g.follow,g.followingFlag&&g.followKnown?L"Unfollow":L"Follow");
    SetWindowTextW(g.like,post&&num(&g.data,selected_token(),"liked_by_user")?L"Unlike":L"Like");
}
static void mv(HWND h,int x,int y,int w,int ht){MoveWindow(h,x,y,maxint(1,w),maxint(1,ht),TRUE);}
static void layout(void){
    RECT rc;GetClientRect(g.h,&rc);int w=rc.right,h=rc.bottom,m=16,mid=maxint(310,w*42/100);
    int rx=mid+10,rw=w-rx-m,lw=mid-m-10;
    mv(g.title,m,10,250,42);mv(g.who,w-230,18,214,25);
    HWND toolbar[]={g.home,g.me,g.refresh,g.newpost,g.scheduled,g.followers,g.following,g.login,g.theme};
    int weights[]={84,98,84,95,106,91,91,85,80};int sum=0;for(size_t i=0;i<ARR(weights);i++)sum+=weights[i];
    int x=m;int usable=w-2*m-(int)(ARR(toolbar)-1)*6;
    for(size_t i=0;i<ARR(toolbar);i++){int ww=usable*weights[i]/sum;mv(toolbar[i],x,59,ww,34);x+=ww+6;}
    mv(g.context,m,107,w-390,30);mv(g.prev,w-350,106,50,29);mv(g.page,w-294,106,67,29);mv(g.jump,w-221,106,43,29);mv(g.next,w-172,106,50,29);mv(g.follow,w-116,106,100,29);
    mv(g.list,m,147,lw,h-194);
    int detailH=maxint(175,(h-270)*56/100);mv(g.detail,rx,147,rw,detailH);
    int y=153+detailH;
    HWND row[]={g.like,g.author,g.edit,g.del,g.media,g.link};
    int bw=(rw-5*5)/6;
    for(size_t i=0;i<ARR(row);i++)mv(row[i],rx+(int)i*(bw+5),y,bw,30);
    y+=39;
    mv(g.comments,rx,y,rw,maxint(55,h-y-111));
    y=h-104;mv(g.comment,rx,y,rw-87,29);mv(g.send,rx+rw-81,y,81,29);
    mv(g.delComment,rx,y+35,(rw-5)/2,26);mv(g.remove,rx+(rw+5)/2,y+35,(rw-5)/2,26);
    mv(g.status,m,h-32,w-2*m,25);
    ListView_SetColumnWidth(g.list,0,maxint(80,lw*24/100));
    ListView_SetColumnWidth(g.list,1,maxint(100,lw*49/100));
    ListView_SetColumnWidth(g.list,2,maxint(48,lw*12/100));
    ListView_SetColumnWidth(g.list,3,maxint(60,lw*15/100-20));
}
static void apply_theme(void){
    COLORREF back=g.dark?RGB(25,29,37):RGB(244,247,251);
    COLORREF pane=g.dark?RGB(35,41,53):RGB(255,255,255);
    COLORREF fg=g.dark?RGB(228,235,247):RGB(28,38,53);
    if(g.bg)DeleteObject(g.bg);if(g.field)DeleteObject(g.field);
    g.bg=CreateSolidBrush(back);g.field=CreateSolidBrush(pane);
    ListView_SetBkColor(g.list,pane);ListView_SetTextBkColor(g.list,pane);ListView_SetTextColor(g.list,fg);
    SetWindowTextW(g.theme,g.dark?L"Light":L"Dark");
    InvalidateRect(g.h,NULL,TRUE);RedrawWindow(g.h,NULL,NULL,RDW_INVALIDATE|RDW_ALLCHILDREN);
}

/* Small native dialogs, no resource compiler needed. */
#define D_OK 201
#define D_CANCEL 202
#define D_BROWSE 203
typedef struct {
    HWND h,a,b,c,ok,owner;int kind,done,accepted;
    const wchar_t *title,*labelA,*labelB,*initial;
    wchar_t *resultA,*resultB;wchar_t file[MAX_PATH];
} Dialog;
enum { D_LOGIN=1,D_COMPOSE,D_EDIT,D_INPUT,D_CANVAS };
static int choose_file(HWND owner,wchar_t *out,const wchar_t *filter){
    OPENFILENAMEW of={0};of.lStructSize=sizeof of;of.hwndOwner=owner;of.lpstrFilter=filter;of.lpstrFile=out;of.nMaxFile=MAX_PATH;of.Flags=OFN_EXPLORER|OFN_FILEMUSTEXIST|OFN_PATHMUSTEXIST|OFN_NOCHANGEDIR;return GetOpenFileNameW(&of);
}
static HWND dctl(Dialog*d,const wchar_t*c,const wchar_t*t,DWORD style,DWORD ex,int id,int x,int y,int w,int ht){
    HWND h=CreateWindowExW(ex,c,t,WS_CHILD|WS_VISIBLE|style,x,y,w,ht,d->h,WID(id),inst,NULL);
    SendMessageW(h,WM_SETFONT,(WPARAM)g.font,TRUE);return h;
}
static LRESULT CALLBACK dialog_proc(HWND h,UINT msg,WPARAM wp,LPARAM lp){
    Dialog*d=(Dialog*)GetWindowLongPtrW(h,GWLP_USERDATA);
    if(msg==WM_NCCREATE){d=(Dialog*)((CREATESTRUCTW*)lp)->lpCreateParams;d->h=h;SetWindowLongPtrW(h,GWLP_USERDATA,(LONG_PTR)d);}
    if(!d)return DefWindowProcW(h,msg,wp,lp);
    switch(msg){
    case WM_CREATE:{
        RECT rc;GetClientRect(h,&rc);int width=rc.right-32;
        dctl(d,L"STATIC",d->labelA,0,0,0,16,14,width,23);
        int multi=d->kind==D_COMPOSE||d->kind==D_EDIT||d->kind==D_CANVAS;
        int aHeight=multi?160:28;
        d->a=dctl(d,L"EDIT",d->initial?d->initial:L"",WS_TABSTOP|ES_AUTOHSCROLL|(multi?(ES_MULTILINE|ES_AUTOVSCROLL|WS_VSCROLL|ES_WANTRETURN):0),WS_EX_CLIENTEDGE,301,16,39,width,aHeight);
        SendMessageW(d->a,EM_SETLIMITTEXT,multi?1000000:2048,0);
        int y=39+aHeight+10;
        if(d->kind==D_LOGIN||d->kind==D_COMPOSE||d->kind==D_CANVAS){
            dctl(d,L"STATIC",d->labelB,0,0,0,16,y,width,22);y+=23;
            d->b=dctl(d,L"EDIT",L"",WS_TABSTOP|ES_AUTOHSCROLL|(d->kind==D_LOGIN?ES_PASSWORD:0),WS_EX_CLIENTEDGE,302,16,y,width,28);
            SendMessageW(d->b,EM_SETLIMITTEXT,2048,0);y+=39;
        }
        if(d->kind==D_COMPOSE){
            d->c=dctl(d,L"STATIC",L"No attachment",SS_PATHELLIPSIS,0,0,16,y+5,width-113,23);
            dctl(d,L"BUTTON",L"Browse...",WS_TABSTOP,0,D_BROWSE,width-85,y,101,28);y+=38;
        }
        int yy=rc.bottom-48;
        d->ok=dctl(d,L"BUTTON",d->kind==D_LOGIN?L"Log in":d->kind==D_COMPOSE?L"Publish":L"OK",WS_TABSTOP|BS_DEFPUSHBUTTON,0,D_OK,width-194,yy,103,30);
        dctl(d,L"BUTTON",L"Cancel",WS_TABSTOP,0,D_CANCEL,width-82,yy,98,30);
        SetFocus(d->a);return 0;
    }
    case WM_COMMAND:
        if(LOWORD(wp)==D_BROWSE){
            if(choose_file(h,d->file,L"All files\0*.*\0Images\0*.jpg;*.jpeg;*.png;*.gif;*.webp;*.bmp\0\0"))SetWindowTextW(d->c,d->file);
            return 0;
        }else if(LOWORD(wp)==D_OK){
            d->resultA=get_window_text(d->a);d->resultB=d->b?get_window_text(d->b):NULL;
            if(d->kind==D_LOGIN&&(!d->resultA||!*d->resultA||!d->resultB||!*d->resultB)){
                free(d->resultA);free(d->resultB);d->resultA=d->resultB=NULL;message(h,L"Enter a username and password.");return 0;
            }
            if(d->kind==D_LOGIN)SetWindowTextW(d->b,L"");
            d->accepted=1;DestroyWindow(h);return 0;
        }else if(LOWORD(wp)==D_CANCEL){DestroyWindow(h);return 0;}
        break;
    case WM_CLOSE:DestroyWindow(h);return 0;
    case WM_DESTROY:d->done=1;return 0;
    }
    return DefWindowProcW(h,msg,wp,lp);
}
static int show_dialog(Dialog*d){
    int width=d->kind==D_LOGIN?480:600;
    int height=d->kind==D_LOGIN?255:d->kind==D_COMPOSE?420:d->kind==D_CANVAS?380:d->kind==D_EDIT?310:180;
    RECT rect;GetWindowRect(g.h,&rect);int x=(rect.left+rect.right-width)/2,y=(rect.top+rect.bottom-height)/2;
    d->owner=g.h;EnableWindow(g.h,FALSE);
    HWND h=CreateWindowExW(WS_EX_DLGMODALFRAME|WS_EX_CONTROLPARENT,L"VrlinDialog",d->title,WS_CAPTION|WS_SYSMENU|WS_POPUP,x,y,width,height,g.h,NULL,inst,d);
    if(!h){EnableWindow(g.h,TRUE);return 0;}
    ShowWindow(h,SW_SHOW);SetForegroundWindow(h);SetFocus(d->a);
    MSG msg;while(!d->done){BOOL rr=GetMessageW(&msg,NULL,0,0);if(rr<=0){if(rr==0)PostQuitMessage((int)msg.wParam);break;}
        if(msg.message==WM_KEYDOWN&&msg.wParam==VK_ESCAPE){DestroyWindow(h);continue;}
        if(msg.message==WM_KEYDOWN&&msg.wParam==VK_RETURN&&d->kind!=D_COMPOSE&&d->kind!=D_EDIT&&d->kind!=D_CANVAS){SendMessageW(h,WM_COMMAND,D_OK,0);continue;}
        if(!IsDialogMessageW(h,&msg)){TranslateMessage(&msg);DispatchMessageW(&msg);}
    }
    if(IsWindow(h))DestroyWindow(h);EnableWindow(g.h,TRUE);SetForegroundWindow(g.h);return d->accepted;
}
static void dialog_free(Dialog*d){
    if(d->resultB&&d->kind==D_LOGIN)SecureZeroMemory(d->resultB,wcslen(d->resultB)*sizeof(wchar_t));
    free(d->resultA);free(d->resultB);
}
static void browser(const wchar_t*u){
    if(!u||!(_wcsnicmp(u,L"https://",8)==0||_wcsnicmp(u,L"http://",7)==0)){message(g.h,L"Only HTTP and HTTPS links can be opened.");return;}
    if((INT_PTR)ShellExecuteW(g.h,L"open",u,NULL,NULL,SW_SHOWNORMAL)<=32)error(g.h,L"Could not open your browser.");
}
static void copy_to_clipboard(const wchar_t*s){
    size_t n=(wcslen(s)+1)*sizeof *s;HGLOBAL mem=GlobalAlloc(GMEM_MOVEABLE,n);
    if(!mem)return;void*p=GlobalLock(mem);if(!p){GlobalFree(mem);return;}memcpy(p,s,n);GlobalUnlock(mem);
    if(!OpenClipboard(g.h)){GlobalFree(mem);return;}EmptyClipboard();
    if(!SetClipboardData(CF_UNICODETEXT,mem))GlobalFree(mem);else status(L"Link copied to clipboard.");
    CloseClipboard();
}
static void media_open(void){
    int t=selected_token();if(t<0)return;
    char *c=field(&g.data,t,"canvas_code"),*s=field(&g.data,t,"image");long long id=selected_post();
    if((c&&*c)||(s&&!strncmp(s,"canvas://",9))){wchar_t u[120];fmtw(u,ARR(u),L"https://vrlin.app/iframe.php?id=%lld",id);browser(u);}
    else if(s&&*s){
        wchar_t*w=wide(s);
        if(w&&(_wcsnicmp(w,L"https://",8)==0||_wcsnicmp(w,L"http://",7)==0))browser(w);
        else if(w&&(!wcschr(w,L':'))&&!wcsstr(w,L"..")&&!wcschr(w,L'\\')){
            wchar_t u[4096];fmtw(u,ARR(u),L"%ls/%ls",ORIGIN,w[0]==L'/'?w+1:w);browser(u);
        }else message(g.h,L"Unsupported media URL.");free(w);
    }else{
        char *txt=displayfield(&g.data,t,"content");char *p=txt?strstr(txt,"https://"):NULL;if(!p&&txt)p=strstr(txt,"http://");
        if(p){char *end=p;while(*end&&!isspace((unsigned char)*end)&&*end!='"'&&*end!='<'&&*end!='>')end++;*end=0;wchar_t*w=wide(p);browser(w);free(w);}
        else message(g.h,L"No attachment or web link in this post.");free(txt);
    }
    free(c);free(s);
}
static int need_login(void){if(!g.uid){message(g.h,L"Log in to use this action.");return 0;}return 1;}
static long long input_id(const wchar_t*title){
    Dialog d={0};d.kind=D_INPUT;d.title=title;d.labelA=L"Numeric ID";
    long long id=0;if(show_dialog(&d)&&d.resultA){wchar_t*end;id=wcstoll(d.resultA,&end,10);if(*end||id<=0){message(g.h,L"Enter a valid positive ID.");id=0;}}
    dialog_free(&d);return id;
}
static void compose(int kind){
    if(!need_login())return;
    Dialog d={0};d.kind=kind;
    d.title=kind==D_EDIT?L"Edit post":kind==D_CANVAS?L"New Canvas post":L"Create a post";
    d.labelA=kind==D_CANVAS?L"JavaScript for your Canvas post":L"Content";
    d.labelB=kind==D_CANVAS?L"Post caption (optional)":L"Publish on (optional, Sofia time: YYYY-MM-DD HH:MM)";
    wchar_t*initial=NULL;
    if(kind==D_EDIT){char*s=displayfield(&g.data,selected_token(),"content");initial=wide(s);free(s);d.initial=initial;}
    if(show_dialog(&d)){
        char *a=utf8(d.resultA),*b=utf8(d.resultB);
        if((!a||!*a)&&!*d.file){message(g.h,L"Write some content or choose an attachment.");}
        else if(kind==D_COMPOSE&&b&&*b){
            int year,month,day,hour,minute;char extra;SYSTEMTIME st={0};FILETIME ft;
            if(sscanf(b,"%d-%d-%d %d:%d%c",&year,&month,&day,&hour,&minute,&extra)!=5||
                year<2020||year>9999||month<1||month>12||day<1||day>31||hour<0||hour>23||minute<0||minute>59){
                message(g.h,L"Use YYYY-MM-DD HH:MM for the schedule. Nothing was posted.");
            }else{
                st.wYear=(WORD)year;st.wMonth=(WORD)month;st.wDay=(WORD)day;st.wHour=(WORD)hour;st.wMinute=(WORD)minute;
                if(!SystemTimeToFileTime(&st,&ft))message(g.h,L"Invalid calendar date. Nothing was posted.");
                else if(confirm(g.h,L"Publish with this scheduled time (Europe/Sofia)? A past time is published immediately by Vrlin.")){
                    Request*r=request(A_ADD,"add_post",1);param(r,"content",a);param(r,"scheduled_at",b);setfile(r,d.file,"image");launch(r);
                }
            }
        }
        else{
            Request*r=request(kind==D_EDIT?A_EDIT:kind==D_CANVAS?A_CANVAS:A_ADD,kind==D_EDIT?"edit_post":kind==D_CANVAS?"add_canvas_post":"add_post",1);
            if(kind==D_EDIT){number(r,"post_id",selected_post());param(r,"content",a);}
            else if(kind==D_CANVAS){param(r,"content",b&&*b?b:"Canvas post");param(r,"canvas_code",a);}
            else{param(r,"content",a);if(b&&*b)param(r,"scheduled_at",b);setfile(r,d.file,"image");}
            launch(r);
        }
        free(a);free(b);
    }
    free(initial);dialog_free(&d);
}
static void handle_command(int id){
    if(g.busy&&id!=C_WEB&&id!=C_QUIT)return;
    long long pid=selected_post(),owner=selected_owner();int t=selected_token();
    switch(id){
    case C_HOME:g.profile=0;g.mode=FEED;g.pageNo=g.pages=1;g.selectedId=0;jfree(&g.data);g.array=-1;fill_list();update_title();load_feed(1);break;
    case C_ME:if(need_login())open_profile(g.uid);break;
    case C_PROFILE:{long long i=input_id(L"Open user profile");if(i)open_profile(i);break;}
    case C_POST_ID:{long long i=input_id(L"Open post");if(i)load_single(i);break;}
    case C_LOGIN:
        if(g.uid){if(confirm(g.h,L"Log out of Vrlin?"))launch(request(A_LOGOUT,"logout",1));}
        else{
            Dialog d={0};d.kind=D_LOGIN;d.title=L"Log in or create account";d.labelA=L"Username";d.labelB=L"Password (new username creates an account)";
            if(show_dialog(&d)){
                char*a=utf8(d.resultA),*b=utf8(d.resultB);char avatar[160];
                snprintf(avatar,sizeof avatar,"https://api.dicebear.com/9.x/adventurer/svg?seed=%llu",(unsigned long long)GetTickCount64());
                Request*r=request(A_LOGIN,"login",1);param(r,"username",a);param(r,"password",b);param(r,"avatar",avatar);if(b)SecureZeroMemory(b,strlen(b));free(a);free(b);launch(r);
            }dialog_free(&d);
        }break;
    case C_REFRESH:refresh();break;
    case C_NEW:compose(D_COMPOSE);break;
    case C_CANVAS:compose(D_CANVAS);break;
    case C_PREV:if(g.mode==FEED&&g.pageNo>1)load_feed(g.pageNo-1);break;
    case C_NEXT:if(g.mode==FEED&&g.pageNo<g.pages)load_feed(g.pageNo+1);break;
    case C_JUMP:{
        wchar_t *p=get_window_text(g.page);wchar_t*end;long n=p?wcstol(p,&end,10):0;
        if(p&&!*end&&n>=1&&n<=g.pages)load_feed((int)n);else message(g.h,L"Page is outside the available range.");free(p);break;
    }
    case C_SEND:if(pid&&need_login()){
        char*s=getu(g.comment);if(s&&*s){Request*r=request(A_COMMENT,"add_comment",1);number(r,"post_id",pid);param(r,"text",s);launch(r);}free(s);
        }break;
    case C_LIKE:if(pid&&need_login())do_mutation(A_LIKE,"toggle_like","post_id",pid);break;
    case C_AUTHOR:if(owner)open_profile(owner);break;
    case C_EDIT:if(pid&&owner==g.uid&&g.uid)compose(D_EDIT);break;
    case C_DELETE:if(pid&&owner==g.uid&&g.uid&&confirm(g.h,L"Permanently delete this post?"))do_mutation(A_DELETE,"delete_post","post_id",pid);break;
    case C_DEL_COMMENT:{int c=chosen_comment();if(c>=0&&g.uid&&num(&g.data,c,"user_id")==g.uid&&confirm(g.h,L"Delete this comment?"))do_mutation(A_DELETE_COMMENT,"delete_comment","comment_id",num(&g.data,c,"id"));break;}
    case C_MEDIA:if(pid)media_open();break;
    case C_LINK:if(pid){wchar_t u[150];fmtw(u,ARR(u),L"%ls/?post=%lld",ORIGIN,pid);browser(u);}break;
    case C_SHARE:{
        wchar_t u[180];
        if(g.profile)fmtw(u,ARR(u),L"%ls/?user=%lld",ORIGIN,g.profile);
        else if(pid)fmtw(u,ARR(u),L"%ls/?post=%lld",ORIGIN,pid);
        else fmtw(u,ARR(u),L"%ls/",ORIGIN);
        copy_to_clipboard(u);break;
    }
    case C_SCHEDULED:if(need_login())launch(request(A_SCHEDULED,"get_scheduled_posts",0));break;
    case C_FOLLOWERS:if(need_login())launch(request(A_FOLLOWERS,"get_followers",0));break;
    case C_FOLLOWING:if(need_login())launch(request(A_FOLLOWING,"get_following",0));break;
    case C_FOLLOW:if(g.profile&&g.profile!=g.uid&&g.followKnown&&need_login())do_mutation(g.followingFlag?A_UNFOLLOW:A_FOLLOW,g.followingFlag?"unfollow":"follow",g.followingFlag?"unfollow_id":"follow_id",g.profile);break;
    case C_REMOVE:
        if(is_people()&&owner&&g.uid&&confirm(g.h,L"Remove this connection?"))
            do_mutation(g.mode==FOLLOWERS?A_REMOVE:A_UNFOLLOW,g.mode==FOLLOWERS?"remove_follower":"unfollow","unfollow_id",owner);
        break;
    case C_THEME:g.dark=!g.dark;apply_theme();if(g.uid){Request*r=request(A_THEME,"set_theme",1);param(r,"theme",g.dark?"dark":"light");launch(r);}break;
    case C_AVATAR:if(need_login()){
        wchar_t p[MAX_PATH]=L"";if(choose_file(g.h,p,L"Image files\0*.png;*.jpg;*.jpeg;*.gif;*.webp;*.bmp\0All files\0*.*\0\0")){Request*r=request(A_AVATAR,"update_avatar",1);setfile(r,p,"avatar");launch(r);}
        }break;
    case C_DICE:if(need_login()&&confirm(g.h,L"Replace your current avatar with a new DiceBear avatar?")){
        char avatar[160];snprintf(avatar,sizeof avatar,"https://api.dicebear.com/9.x/adventurer/svg?seed=%llu",(unsigned long long)GetTickCount64());Request*r=request(A_AVATAR,"update_avatar_url",1);param(r,"avatar",avatar);launch(r);
        }break;
    case C_AVATAR_URL:if(need_login()){
        Dialog d={0};d.kind=D_INPUT;d.title=L"Set avatar URL";d.labelA=L"HTTPS image URL";if(show_dialog(&d)&&d.resultA){
            if(_wcsnicmp(d.resultA,L"https://",8))message(g.h,L"Enter an HTTPS URL.");
            else{char*s=utf8(d.resultA);Request*r=request(A_AVATAR,"update_avatar_url",1);param(r,"avatar",s);free(s);launch(r);}
        }dialog_free(&d);
        }break;
    case C_WEB:browser(ORIGIN L"/");break;
    case C_QUIT:SendMessageW(g.h,WM_CLOSE,0,0);break;
    }
    (void)t;
}
static void menus(HWND h){
    HMENU root=CreateMenu(),a=CreatePopupMenu(),b=CreatePopupMenu(),c=CreatePopupMenu(),d=CreatePopupMenu();
    AppendMenuW(a,MF_STRING,C_LOGIN,L"Log in / out");AppendMenuW(a,MF_STRING,C_HOME,L"Newsfeed");
    AppendMenuW(a,MF_STRING,C_ME,L"My profile");AppendMenuW(a,MF_STRING,C_PROFILE,L"Open profile by ID...");
    AppendMenuW(a,MF_STRING,C_POST_ID,L"Open post by ID...");AppendMenuW(a,MF_STRING,C_REFRESH,L"Refresh\tF5");
    AppendMenuW(a,MF_SEPARATOR,0,NULL);AppendMenuW(a,MF_STRING,C_QUIT,L"Exit");
    AppendMenuW(b,MF_STRING,C_NEW,L"New post\tCtrl+N");AppendMenuW(b,MF_STRING,C_CANVAS,L"New Canvas post");
    AppendMenuW(b,MF_STRING,C_EDIT,L"Edit selected post");AppendMenuW(b,MF_STRING,C_DELETE,L"Delete selected post");
    AppendMenuW(b,MF_STRING,C_SCHEDULED,L"Scheduled posts");AppendMenuW(b,MF_STRING,C_SHARE,L"Copy profile or post link");
    AppendMenuW(c,MF_STRING,C_FOLLOWERS,L"Followers");AppendMenuW(c,MF_STRING,C_FOLLOWING,L"Following");
    AppendMenuW(c,MF_STRING,C_AVATAR,L"Upload avatar...");AppendMenuW(c,MF_STRING,C_DICE,L"Random DiceBear avatar");
    AppendMenuW(c,MF_STRING,C_AVATAR_URL,L"Set avatar URL...");AppendMenuW(c,MF_STRING,C_THEME,L"Toggle light / dark theme");
    AppendMenuW(d,MF_STRING,401,L"AI");AppendMenuW(d,MF_STRING,402,L"Mail");AppendMenuW(d,MF_STRING,403,L"Chat");
    AppendMenuW(d,MF_STRING,404,L"Reels");AppendMenuW(d,MF_STRING,405,L"Users");AppendMenuW(d,MF_STRING,406,L"Games");
    AppendMenuW(d,MF_STRING,407,L"Analytics");AppendMenuW(d,MF_STRING,408,L"Code");AppendMenuW(d,MF_STRING,409,L"Music");
    AppendMenuW(d,MF_STRING,410,L"Blogs");AppendMenuW(d,MF_STRING,C_WEB,L"Open Vrlin website");
    AppendMenuW(root,MF_POPUP,(UINT_PTR)a,L"Vrlin");AppendMenuW(root,MF_POPUP,(UINT_PTR)b,L"Posts");
    AppendMenuW(root,MF_POPUP,(UINT_PTR)c,L"Account");AppendMenuW(root,MF_POPUP,(UINT_PTR)d,L"Services");SetMenu(h,root);
}
static void create_ui(void){
    g.font=CreateFontW(-17,0,0,0,FW_NORMAL,FALSE,FALSE,FALSE,DEFAULT_CHARSET,OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,DEFAULT_PITCH|FF_DONTCARE,L"Segoe UI");
    g.heading=CreateFontW(-30,0,0,0,FW_SEMIBOLD,FALSE,FALSE,FALSE,DEFAULT_CHARSET,OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,DEFAULT_PITCH|FF_DONTCARE,L"Segoe UI");
    g.title=make(L"STATIC",L"Vrlin",SS_LEFT,0,0);SendMessageW(g.title,WM_SETFONT,(WPARAM)g.heading,TRUE);
    g.who=make(L"STATIC",L"Guest",SS_RIGHT,0,0);
    g.context=make(L"STATIC",L"Newsfeed",SS_LEFT|SS_CENTERIMAGE,0,0);
    g.home=button(L"Home",C_HOME);g.me=button(L"My profile",C_ME);g.refresh=button(L"Refresh",C_REFRESH);
    g.newpost=button(L"New post",C_NEW);g.scheduled=button(L"Scheduled",C_SCHEDULED);
    g.followers=button(L"Followers",C_FOLLOWERS);g.following=button(L"Following",C_FOLLOWING);
    g.login=button(L"Log in",C_LOGIN);g.theme=button(L"Dark",C_THEME);
    g.prev=button(L"<",C_PREV);g.next=button(L">",C_NEXT);g.jump=button(L"Go",C_JUMP);g.follow=button(L"Follow",C_FOLLOW);
    g.page=make(L"EDIT",L"1",WS_TABSTOP|ES_NUMBER|ES_CENTER|ES_AUTOHSCROLL,WS_EX_CLIENTEDGE,C_PAGE);
    SendMessageW(g.page,EM_SETLIMITTEXT,9,0);
    g.list=make(WC_LISTVIEWW,L"",LVS_REPORT|LVS_SINGLESEL|LVS_SHOWSELALWAYS|WS_TABSTOP,WS_EX_CLIENTEDGE,C_LIST);
    ListView_SetExtendedListViewStyle(g.list,LVS_EX_FULLROWSELECT|LVS_EX_DOUBLEBUFFER|LVS_EX_LABELTIP);
    const wchar_t*names[]={L"Author",L"Post / user ID",L"Likes",L"Replies"};
    for(int i=0;i<4;i++){LVCOLUMNW col={0};col.mask=LVCF_TEXT|LVCF_WIDTH;col.pszText=(LPWSTR)names[i];col.cx=i==1?220:90;ListView_InsertColumn(g.list,i,&col);}
    g.detail=make(L"EDIT",L"Loading...",WS_TABSTOP|ES_MULTILINE|ES_READONLY|ES_AUTOVSCROLL|WS_VSCROLL,WS_EX_CLIENTEDGE,C_DETAIL);
    SendMessageW(g.detail,EM_SETLIMITTEXT,0,0);
    g.like=button(L"Like",C_LIKE);g.author=button(L"Profile",C_AUTHOR);g.edit=button(L"Edit",C_EDIT);
    g.del=button(L"Delete",C_DELETE);g.media=button(L"Media",C_MEDIA);g.link=button(L"Web post",C_LINK);
    g.comments=make(L"LISTBOX",L"",WS_TABSTOP|LBS_NOTIFY|LBS_NOINTEGRALHEIGHT|WS_VSCROLL,WS_EX_CLIENTEDGE,C_COMMENTS);
    g.comment=make(L"EDIT",L"",WS_TABSTOP|ES_AUTOHSCROLL,WS_EX_CLIENTEDGE,C_COMMENT);
    SendMessageW(g.comment,EM_SETLIMITTEXT,16384,0);
    SendMessageW(g.comment,EM_SETCUEBANNER,TRUE,(LPARAM)L"Write a comment...");
    g.send=button(L"Send",C_SEND);g.delComment=button(L"Delete comment",C_DEL_COMMENT);g.remove=button(L"Remove connection",C_REMOVE);
    g.status=make(L"STATIC",L"Ready",SS_LEFT|SS_CENTERIMAGE,0,0);
    menus(g.h);apply_theme();update_title();layout();update_buttons();
}
static LRESULT CALLBACK wndproc(HWND h,UINT msg,WPARAM wp,LPARAM lp){
    switch(msg){
    case WM_CREATE:g.h=h;create_ui();return 0;
    case WM_SIZE:if(g.status)layout();return 0;
    case WM_GETMINMAXINFO:{
        MINMAXINFO*m=(MINMAXINFO*)lp;m->ptMinTrackSize.x=900;m->ptMinTrackSize.y=650;return 0;
    }
    case WM_ERASEBKGND:{RECT r;GetClientRect(h,&r);FillRect((HDC)wp,&r,g.bg?g.bg:(HBRUSH)(COLOR_WINDOW+1));return 1;}
    case WM_CTLCOLORSTATIC:{
        HDC dc=(HDC)wp;SetTextColor(dc,g.dark?RGB(230,235,245):RGB(28,38,53));
        if((HWND)lp==g.detail){SetBkColor(dc,g.dark?RGB(35,41,53):RGB(255,255,255));return (LRESULT)g.field;}
        SetBkColor(dc,g.dark?RGB(25,29,37):RGB(244,247,251));return (LRESULT)g.bg;
    }
    case WM_CTLCOLOREDIT:case WM_CTLCOLORLISTBOX:{
        HDC dc=(HDC)wp;SetTextColor(dc,g.dark?RGB(230,235,245):RGB(28,38,53));SetBkColor(dc,g.dark?RGB(35,41,53):RGB(255,255,255));return (LRESULT)g.field;
    }
    case WM_COMMAND:
        if(LOWORD(wp)==C_COMMENTS&&HIWORD(wp)==LBN_SELCHANGE){update_buttons();return 0;}
        if(LOWORD(wp)==C_COMMENTS&&HIWORD(wp)==LBN_DBLCLK){
            int cmt=chosen_comment();if(cmt>=0){char *raw=displayfield(&g.data,cmt,"text");wchar_t *txt=wide(raw);message(h,txt?txt:L"");free(raw);free(txt);}return 0;
        }
        if(LOWORD(wp)>=401&&LOWORD(wp)<=410){
            static const wchar_t*paths[]={L"/ai",L"/mail",L"/vrlchat",L"/reels",L"/users.php",L"/games",L"/analytics",L"/code",L"/music",L"/blogs"};
            wchar_t u[120];fmtw(u,ARR(u),L"%ls%ls",ORIGIN,paths[LOWORD(wp)-401]);browser(u);return 0;
        }
        if(HIWORD(wp)==BN_CLICKED||lp==0)handle_command(LOWORD(wp));return 0;
    case WM_NOTIFY:{
        NMHDR*n=(NMHDR*)lp;
        if(n->idFrom==C_LIST){
            if(n->code==LVN_ITEMCHANGED){
                NMLISTVIEW*v=(NMLISTVIEW*)lp;
                if((v->uChanged&LVIF_STATE)&&(v->uNewState&LVIS_SELECTED)&&!(v->uOldState&LVIS_SELECTED)){
                    g.selected=v->iItem;show_selection();
                }
            }else if(n->code==NM_DBLCLK&&!g.busy){
                NMITEMACTIVATE*a=(NMITEMACTIVATE*)lp;if(a->iItem>=0){
                    if(is_people())open_profile(selected_owner());
                    else if(selected_post()&&g.mode!=SINGLE)load_single(selected_post());
                }
            }
        }
        return 0;
    }
    case WM_RESULT:completed((Request*)lp);return 0;
    case WM_CLOSE:if(g.busy){message(h,L"A request is in progress. Please wait for it to finish.");return 0;}DestroyWindow(h);return 0;
    case WM_DESTROY:
        jfree(&g.data);free(g.rowTokens);free(g.commentTokens);free(g.username);free(g.avatar);free(g.profileName);
        if(session){WinHttpCloseHandle(session);session=NULL;}
        if(g.bg)DeleteObject(g.bg);if(g.field)DeleteObject(g.field);
        if(g.font)DeleteObject(g.font);if(g.heading)DeleteObject(g.heading);
        PostQuitMessage(0);return 0;
    }
    return DefWindowProcW(h,msg,wp,lp);
}
int WINAPI wWinMain(HINSTANCE instance,HINSTANCE previous,LPWSTR cmd,int show){
    (void)previous;(void)cmd;inst=instance;
    SetProcessDPIAware();
    INITCOMMONCONTROLSEX ic={sizeof ic,ICC_LISTVIEW_CLASSES|ICC_STANDARD_CLASSES};
    InitCommonControlsEx(&ic);
    WNDCLASSEXW wc={0};wc.cbSize=sizeof wc;wc.hInstance=inst;wc.lpfnWndProc=wndproc;wc.lpszClassName=L"VrlinNativeWindow";
    wc.hCursor=LoadCursorW(NULL,IDC_ARROW);wc.hIcon=LoadIconW(NULL,IDI_APPLICATION);wc.hIconSm=wc.hIcon;
    if(!RegisterClassExW(&wc))return 1;
    wc.lpfnWndProc=dialog_proc;wc.lpszClassName=L"VrlinDialog";wc.hbrBackground=(HBRUSH)(COLOR_WINDOW+1);
    if(!RegisterClassExW(&wc))return 1;
    g.pageNo=g.pages=1;g.mode=FEED;g.array=-1;g.selected=-1;g.detailToken=-1;
    session=WinHttpOpen(L"VrlinDesktop/1.0",WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,WINHTTP_NO_PROXY_NAME,WINHTTP_NO_PROXY_BYPASS,0);
    if(session)WinHttpSetTimeouts(session,10000,15000,30000,30000);
    HWND h=CreateWindowExW(0,L"VrlinNativeWindow",L"Vrlin - Desktop",WS_OVERLAPPEDWINDOW|WS_CLIPCHILDREN,CW_USEDEFAULT,CW_USEDEFAULT,1150,770,NULL,NULL,inst,NULL);
    if(!h){if(session)WinHttpCloseHandle(session);return 1;}
    ShowWindow(h,show);UpdateWindow(h);launch(request(A_ME,"me",0));
    MSG msg;int rc;
    while((rc=GetMessageW(&msg,NULL,0,0))>0){
        if(msg.message==WM_KEYDOWN){
            if(msg.wParam==VK_F5){handle_command(C_REFRESH);continue;}
            if((GetKeyState(VK_CONTROL)&0x8000)&&msg.wParam=='N'){handle_command(C_NEW);continue;}
            if(msg.wParam==VK_RETURN&&msg.hwnd==g.comment){handle_command(C_SEND);continue;}
            if(msg.wParam==VK_RETURN&&msg.hwnd==g.page){handle_command(C_JUMP);continue;}
            if((GetKeyState(VK_CONTROL)&0x8000)&&msg.wParam==VK_LEFT){handle_command(C_PREV);continue;}
            if((GetKeyState(VK_CONTROL)&0x8000)&&msg.wParam==VK_RIGHT){handle_command(C_NEXT);continue;}
        }
        if(!IsDialogMessageW(h,&msg)){TranslateMessage(&msg);DispatchMessageW(&msg);}
    }
    return rc<0?1:(int)msg.wParam;
}
