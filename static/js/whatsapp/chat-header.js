window.WA = window.WA || {};

WA.chatHeader = {
  init({ menuBtn, menuEl, searchBtn, headerInfoEl, menuNewChat, menuTheme, onNewChat }) {
    this.headerInfoEl = headerInfoEl;
    this.headerInfoHtml = headerInfoEl.innerHTML;
    this.searchOpen = false;

    menuBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      menuEl.classList.toggle("open");
    });
    document.addEventListener("click", (e) => {
      if (!menuEl.contains(e.target) && e.target !== menuBtn) {
        menuEl.classList.remove("open");
      }
    });

    menuNewChat.addEventListener("click", () => {
      menuEl.classList.remove("open");
      onNewChat();
    });

    menuTheme.addEventListener("click", () => {
      menuEl.classList.remove("open");
      WA.theme.toggle();
    });

    searchBtn.addEventListener("click", () => {
      menuEl.classList.remove("open");
      this.toggleSearch();
    });
  },

  toggleSearch() {
    this.searchOpen = !this.searchOpen;
    if (this.searchOpen) {
      this.headerInfoEl.innerHTML = "";
      const input = document.createElement("input");
      input.type = "text";
      input.placeholder = "Search in this conversation";
      input.style.cssText = "width:100%;border:none;background:transparent;outline:none;font-size:14px;color:var(--wa-text-primary);";
      input.addEventListener("input", () => WA.messageList.search(input.value));
      this.headerInfoEl.appendChild(input);
      input.focus();
    } else {
      this.headerInfoEl.innerHTML = this.headerInfoHtml;
      WA.messageList.search("");
    }
  }
};
