(() => {
  const form = document.querySelector("[data-checkout-form]");
  if (!form) return;

  const tokenInput = form.querySelector('input[name="checkout_token"]');
  const csrfInput = form.querySelector('input[name="csrfmiddlewaretoken"]');
  const lockPanel = document.getElementById("checkout-lock");
  const userId = form.dataset.checkoutUser;
  const endpoint = form.dataset.checkoutEndpoint;
  const idleLimit = 15 * 60 * 1000;
  const storageKey = `zeroday.checkout.${userId}`;
  let token;
  let tabId;
  let active = false;
  let locked = false;
  let lastActivity = Date.now();
  let hiddenAt = null;
  let channel = null;

  function createToken() {
    if (!window.crypto || !window.crypto.getRandomValues) {
      throw new Error("Secure random token generation is unavailable.");
    }
    if (window.crypto.randomUUID) return window.crypto.randomUUID();
    const bytes = new Uint8Array(16);
    window.crypto.getRandomValues(bytes);
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
  }

  function lock(message) {
    if (locked) return;
    locked = true;
    active = false;
    form.querySelectorAll("input, button").forEach((control) => {
      control.disabled = true;
    });
    lockPanel.querySelector("strong").textContent = message;
    lockPanel.hidden = false;
  }

  async function registerToken() {
    try {
      const response = await fetch(endpoint, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfInput.value,
        },
        body: JSON.stringify({ checkout_token: token }),
      });
      if (response.status === 409) {
        lock("Booking session already active in another tab or device.");
        return false;
      }
      if (!response.ok) {
        lock("Checkout could not be secured. Reload the flight page and try again.");
        return false;
      }
    } catch (error) {
      lock("Checkout could not be secured. Check your connection and reload the flight page.");
      return false;
    }
    tokenInput.value = token;
    active = true;
    if (channel) channel.postMessage({ type: "active", token, tabId });
    return true;
  }

  async function initialize() {
    try {
      tabId = createToken();
      token = sessionStorage.getItem(storageKey);
      if (!token || !/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(token)) {
        token = createToken();
        sessionStorage.setItem(storageKey, token);
      }
    } catch (error) {
      lock("This browser cannot safely keep a checkout token. Enable session storage and reload.");
      return;
    }

    if ("BroadcastChannel" in window) {
      channel = new BroadcastChannel(`airways-checkout-${userId}`);
      channel.onmessage = (event) => {
        if (event.data.type === "ping") {
          if (active) channel.postMessage({ type: "active", token, tabId });
        } else if (
          event.data.type === "active" &&
          event.data.tabId !== tabId &&
          event.data.tabId < tabId
        ) {
          lock("Booking session already active in another tab or device.");
        }
      };
      channel.postMessage({ type: "ping", tabId });
      await new Promise((resolve) => window.setTimeout(resolve, 200));
      if (locked) return;
    }

    await registerToken();
  }

  form.addEventListener("submit", (event) => {
    if (!active || locked || !tokenInput.value) {
      event.preventDefault();
      lock("Checkout is not active. Reload the flight page to start again.");
    }
  });

  ["pointerdown", "keydown", "input"].forEach((eventName) => {
    document.addEventListener(eventName, () => {
      lastActivity = Date.now();
    }, { passive: true });
  });

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      hiddenAt = Date.now();
      return;
    }
    if (hiddenAt && Date.now() - hiddenAt >= idleLimit) {
      lock("Checkout paused after inactivity. Reload the flight page to resume.");
      return;
    }
    hiddenAt = null;
    if (!locked && active) registerToken();
  });

  window.setInterval(() => {
    if (document.hidden || locked || !active) return;
    if (Date.now() - lastActivity >= idleLimit) {
      lock("Checkout paused after inactivity. Reload the flight page to resume.");
      return;
    }
    registerToken();
  }, 5 * 60 * 1000);

  initialize();
})();
