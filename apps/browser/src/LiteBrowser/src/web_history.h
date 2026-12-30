#pragma once
#include <vector>
#include <string>
// Based on LiteBrowser web_history. Move the cursor explicitly so that
// opening a new URL that happens to match a previous visit is unambiguous.
class web_history {
    std::vector<std::wstring> m_items;
    size_t m_current_item=0;
public:
    void url_opened(const std::wstring&,bool replace=false);
    bool back(std::wstring&);
    bool forward(std::wstring&);
    bool canBack() const{return m_current_item>0;}
    bool canForward() const{return m_current_item+1<m_items.size();}
};
