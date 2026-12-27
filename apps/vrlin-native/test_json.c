#include "json.h"
#include <assert.h>
int main(void){
    Json j;
    assert(jparse(&j,"{\"posts\":[{\"id\":\"123\",\"content\":\"Hello \\u0411 \\ud83d\\ude00\",\"comments\":[]}],\"pages\":3,\"success\":true}"));
    int p=jindex(&j,jget(&j,0,"posts"),0);
    assert(jint(&j,jget(&j,p,"id"))==123);
    char *s=jstr(&j,jget(&j,p,"content"));
    assert(strcmp(s,"Hello \xD0\x91 \xF0\x9F\x98\x80")==0);free(s);
    assert(jcount(&j,jget(&j,p,"comments"))==0);
    assert(jint(&j,jget(&j,0,"pages"))==3);
    assert(jbool(&j,jget(&j,0,"success")));
    jfree(&j);
    assert(jparse(&j,"[]"));assert(jcount(&j,0)==0);jfree(&j);
    assert(!jparse(&j,"{\"x\":[1,]}"));assert(!jparse(&j,"true xyz"));
    assert(!jparse(&j,"{\"x\":"));assert(!jparse(&j,"\"\\u00\""));
    puts("JSON parser tests passed.");
}
