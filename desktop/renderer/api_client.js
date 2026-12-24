/**
 * CrownStride 本地桌面后端 API 客户端（REST + SSE 实时流）。
 */
(function () {
  class CrownApiClient {
    constructor() {
      this.baseUrl = "";
      this.token = "";
      this.projectRoot = "";
      this.ready = false;
      this.eventSource = null;
      this.listeners = new Map();
    }

    async init() {
      if (window.crownDesktop && typeof window.crownDesktop.getApiInfo === "function") {
        const info = await window.crownDesktop.getApiInfo();
        this.baseUrl = info.baseUrl || "";
        this.token = info.token || "";
        this.projectRoot = info.projectRoot || "";
        this.ready = Boolean(this.baseUrl);
        return this.ready;
      }
      return false;
    }

    headers(extra = {}) {
      const h = { ...extra };
      if (this.token) h["X-CrownStride-Token"] = this.token;
      return h;
    }

    async get(path) {
      if (!this.ready) throw new Error("桌面后端未连接");
      const res = await fetch(`${this.baseUrl}${path}`, {
        method: "GET",
        headers: this.headers(),
        cache: "no-store",
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      return data;
    }

    async post(path, body = {}) {
      if (!this.ready) throw new Error("桌面后端未连接");
      const res = await fetch(`${this.baseUrl}${path}`, {
        method: "POST",
        headers: this.headers({ "Content-Type": "application/json" }),
        body: JSON.stringify(body),
        cache: "no-store",
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      return data;
    }

    assetUrl(path) {
      if (!this.ready) return "";
      const sep = path.includes("?") ? "&" : "?";
      return `${this.baseUrl}${path}${sep}token=${encodeURIComponent(this.token)}&t=${Date.now()}`;
    }

    staticAssetUrl(path) {
      if (!this.ready) return "";
      const sep = path.includes("?") ? "&" : "?";
      return `${this.baseUrl}${path}${sep}token=${encodeURIComponent(this.token)}`;
    }

    on(eventName, fn) {
      if (!this.listeners.has(eventName)) this.listeners.set(eventName, new Set());
      this.listeners.get(eventName).add(fn);
    }

    emit(eventName, payload) {
      const set = this.listeners.get(eventName);
      if (!set) return;
      for (const fn of set) {
        try {
          fn(payload);
        } catch (err) {
          console.error(`[CrownApi] listener error on ${eventName}:`, err);
        }
      }
    }

    connectEvents() {
      if (!this.ready) return;
      if (this.eventSource) {
        this.eventSource.close();
        this.eventSource = null;
      }
      const url = `${this.baseUrl}/api/events?token=${encodeURIComponent(this.token)}`;
      const es = new EventSource(url);
      this.eventSource = es;

      const knownEvents = [
        "init",
        "career_log",
        "career_state",
        "train_log",
        "train_state",
        "bench_log",
        "bench_state",
        "tool_log",
        "tool_state",
        "alert",
        "heartbeat",
      ];
      for (const name of knownEvents) {
        es.addEventListener(name, (ev) => {
          try {
            this.emit(name, JSON.parse(ev.data));
          } catch {
            // ignore
          }
        });
      }
      es.onerror = () => {
        this.emit("sse_error", {});
      };
    }
  }

  window.CrownApi = new CrownApiClient();
})();
