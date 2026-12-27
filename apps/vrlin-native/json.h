#ifndef VRLIN_JSON_H
#define VRLIN_JSON_H
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <stdio.h>
typedef enum { J_OBJ,J_ARR,J_STR,J_NUM,J_BOOL,J_NULL } JType;
typedef struct { JType type; size_t start,end; int next,count; } JToken;
typedef struct { char *s; JToken *t; int n,cap; size_t pos,len; } Json;
static void jfree(Json *j){ free(j->s); free(j->t); memset(j,0,sizeof *j); }
static void jspace(Json *j){ while(j->pos<j->len && strchr(" \r\n\t",j->s[j->pos])) j->pos++; }
static int jnew(Json *j,JType type) {
    if(j->n>=j->cap){ int cap=j->cap?j->cap*2:128; JToken *p;
        if(cap>2000000) return -1;
        p=(JToken*)realloc(j->t,(size_t)cap*sizeof *p); if(!p)return -1;
        j->t=p;j->cap=cap;
    }
    int t=j->n++; j->t[t]=(JToken){type,j->pos,0,0,0}; return t;
}
static int jhex(char c){ if(c>='0'&&c<='9')return c-'0'; if(c>='a'&&c<='f')return c-'a'+10; if(c>='A'&&c<='F')return c-'A'+10; return -1; }
static int jvalue(Json *j,int depth){
    if(depth>100)return -1;
    jspace(j); if(j->pos>=j->len)return -1;
    char c=j->s[j->pos]; int i=-1;
    if(c=='{'||c=='['){
        char end=c=='{'?'}':']'; i=jnew(j,c=='{'?J_OBJ:J_ARR);if(i<0)return -1;
        j->pos++;jspace(j);
        if(j->s[j->pos]==end)j->pos++;
        else for(;;){
            if(c=='{'){
                jspace(j);if(j->s[j->pos]!='"'||jvalue(j,depth+1)<0)return -1;
                jspace(j);if(j->s[j->pos++]!=':')return -1;
            }
            if(jvalue(j,depth+1)<0)return -1;
            j->t[i].count++;
            jspace(j);if(j->pos>=j->len)return -1;
            char sep=j->s[j->pos++];if(sep==end)break;if(sep!=',')return -1;
        }
    }else if(c=='"'){
        i=jnew(j,J_STR);if(i<0)return -1;j->pos++;
        int closed=0;
        while(j->pos<j->len){
            unsigned char x=(unsigned char)j->s[j->pos++];
            if(x=='"'){closed=1;break;}
            if(x<32)return -1;
            if(x=='\\'){
                if(j->pos>=j->len)return -1;
                char e=j->s[j->pos++];if(e=='u'){
                    if(j->len-j->pos<4)return -1;
                    for(int z=0;z<4;z++)if(jhex(j->s[j->pos++])<0)return -1;
                }else if(!strchr("\"\\/bfnrt",e))return -1;
            }
        }
        if(!closed)return -1;
    }else if(c=='t'||c=='f'||c=='n'){
        const char *lit=c=='t'?"true":c=='f'?"false":"null";
        size_t n=strlen(lit);if(j->len-j->pos<n||memcmp(j->s+j->pos,lit,n))return -1;
        i=jnew(j,c=='n'?J_NULL:J_BOOL);if(i<0)return -1;j->pos+=n;
    }else{
        i=jnew(j,J_NUM);if(i<0)return -1;
        if(c=='-')j->pos++;
        if(j->s[j->pos]=='0')j->pos++;
        else{
            if(j->s[j->pos]<'1'||j->s[j->pos]>'9')return -1;
            while(isdigit((unsigned char)j->s[j->pos]))j->pos++;
        }
        if(j->s[j->pos]=='.'){j->pos++;if(!isdigit((unsigned char)j->s[j->pos]))return -1;while(isdigit((unsigned char)j->s[j->pos]))j->pos++;}
        if(j->s[j->pos]=='e'||j->s[j->pos]=='E'){j->pos++;if(j->s[j->pos]=='+'||j->s[j->pos]=='-')j->pos++;if(!isdigit((unsigned char)j->s[j->pos]))return -1;while(isdigit((unsigned char)j->s[j->pos]))j->pos++;}
    }
    j->t[i].end=j->pos;j->t[i].next=j->n;return i;
}
static int jparse(Json *j,const char *s){
    memset(j,0,sizeof *j);j->len=strlen(s);j->s=(char*)malloc(j->len+1);if(!j->s)return 0;
    memcpy(j->s,s,j->len+1);
    if(j->len>=3&&(unsigned char)s[0]==0xef&&(unsigned char)s[1]==0xbb&&(unsigned char)s[2]==0xbf)j->pos=3;
    if(jvalue(j,0)!=0){jfree(j);return 0;}jspace(j);if(j->pos!=j->len){jfree(j);return 0;}return 1;
}
static int jvalid(const Json *j,int i){return i>=0&&i<j->n;}
static int jeq(const Json*j,int i,const char*s){return jvalid(j,i)&&j->t[i].type==J_STR&&j->t[i].end-j->t[i].start==strlen(s)+2&&!memcmp(j->s+j->t[i].start+1,s,strlen(s));}
static int jget(const Json *j,int i,const char *k){
    if(!jvalid(j,i)||j->t[i].type!=J_OBJ)return -1;
    for(int p=i+1;p<j->t[i].next;){int v=p+1;if(jeq(j,p,k))return v;p=j->t[v].next;}
    return -1;
}
static int jindex(const Json*j,int i,int n){if(!jvalid(j,i)||j->t[i].type!=J_ARR||n<0||n>=j->t[i].count)return -1;int p=i+1;while(n--)p=j->t[p].next;return p;}
static int jcount(const Json*j,int i){return jvalid(j,i)?j->t[i].count:0;}
static int jutf(char *out,unsigned cp){
    if(cp==0||cp>0x10ffff||(cp>=0xd800&&cp<=0xdfff))cp=0xfffd;
    if(cp<0x80){out[0]=(char)cp;return 1;}
    if(cp<0x800){out[0]=(char)(0xc0|(cp>>6));out[1]=(char)(0x80|(cp&63));return 2;}
    if(cp<0x10000){out[0]=(char)(0xe0|(cp>>12));out[1]=(char)(0x80|((cp>>6)&63));out[2]=(char)(0x80|(cp&63));return 3;}
    out[0]=(char)(0xf0|(cp>>18));out[1]=(char)(0x80|((cp>>12)&63));out[2]=(char)(0x80|((cp>>6)&63));out[3]=(char)(0x80|(cp&63));return 4;
}
static char *jstr(const Json*j,int i){
    size_t a=0,b=0;JType type=J_NULL;
    if(jvalid(j,i)){a=j->t[i].start;b=j->t[i].end;type=j->t[i].type;}
    char *o=(char*)malloc((b-a)+1);if(!o)return NULL;size_t n=0;
    if(type==J_NULL||type==J_ARR||type==J_OBJ){o[0]=0;return o;}
    if(type!=J_STR){memcpy(o,j->s+a,b-a);o[b-a]=0;return o;}
    a++;b--;
    while(a<b){
        char c=j->s[a++];if(c!='\\'){o[n++]=c;continue;}
        c=j->s[a++];
        switch(c){
            case 'b':o[n++]='\b';break;case 'f':o[n++]='\f';break;
            case 'n':o[n++]='\n';break;case 'r':o[n++]='\r';break;case 't':o[n++]='\t';break;
            case 'u':{
                unsigned cp=0;for(int z=0;z<4;z++)cp=cp*16+(unsigned)jhex(j->s[a++]);
                if(cp>=0xd800&&cp<=0xdbff&&b-a>=6&&j->s[a]=='\\'&&j->s[a+1]=='u'){
                    unsigned low=0;for(int z=0;z<4;z++)low=low*16+(unsigned)jhex(j->s[a+2+z]);
                    if(low>=0xdc00&&low<=0xdfff){cp=0x10000+((cp-0xd800)<<10)+(low-0xdc00);a+=6;}
                }
                n+=(size_t)jutf(o+n,cp);break;
            }
            default:o[n++]=c;break;
        }
    }
    o[n]=0;return o;
}
static long long jint(const Json*j,int i){char*s=jstr(j,i);long long x=s?strtoll(s,NULL,10):0;free(s);return x;}
static int jbool(const Json*j,int i){if(!jvalid(j,i))return 0;JToken t=j->t[i];return (t.type==J_BOOL&&j->s[t.start]=='t')||jint(j,i)!=0;}
#endif
