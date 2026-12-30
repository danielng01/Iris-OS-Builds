#include "web_history.h"
void web_history::url_opened(const std::wstring& url,bool replace){
    if(!m_items.empty()){
        if(replace||m_items[m_current_item]==url){m_items[m_current_item]=url;return;}
        m_items.erase(m_items.begin()+m_current_item+1,m_items.end());
    }
    m_items.push_back(url);
    if(m_items.size()>128)m_items.erase(m_items.begin());
    m_current_item=m_items.size()-1;
}
bool web_history::back(std::wstring& url){
    if(!canBack())return false;
    url=m_items[--m_current_item];return true;
}
bool web_history::forward(std::wstring& url){
    if(!canForward())return false;
    url=m_items[++m_current_item];return true;
}
