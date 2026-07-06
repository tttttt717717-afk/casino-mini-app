const tg = window.Telegram?.WebApp;
if (tg) {
  tg.ready();
  tg.expand();
}

const initData = tg?.initData || "";

const SYMBOL_EMOJI = {
  cherry: "🍒",
  lemon: "🍋",
  bell: "🔔",
  star: "⭐",
  diamond: "💎",
  seven: "7️⃣",
};

let state = null;
let diceGuess = 1;
let coinChoice = "heads";

async function api(path, options = {}) {
  const res = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-Telegram-Init-Data": initData,
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

function showToast(msg) {
  const toast = document.getElementById("toast");
  toast.textContent = msg;
  toast.classList.remove("hidden");
  setTimeout(() => toast.classList.add("hidden"), 2500);
}

function applyCosmetics() {
  const appEl = document.getElementById("app");
  appEl.className = `table-${state.table_skin}`;
}

function renderBalance() {
  document.getElementById("balance").textContent = state.balance.toLocaleString("ru-RU");
  const bonusBtn = document.getElementById("bonus-btn");
  bonusBtn.disabled = !state.can_claim_bonus;
  bonusBtn.textContent = state.can_claim_bonus ? `Бонус +${state.daily_bonus_amount}` : "Бонус получен";
}

async function refreshMe() {
  state = await api("/api/me");
  renderBalance();
  applyCosmetics();
}

function setupTabs() {
  document.querySelectorAll(".tab").forEach((tabBtn) => {
    tabBtn.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      tabBtn.classList.add("active");
      document.getElementById(`tab-${tabBtn.dataset.tab}`).classList.add("active");
    });
  });
}

function setupBonus() {
  document.getElementById("bonus-btn").addEventListener("click", async () => {
    try {
      state = await api("/api/bonus/claim", { method: "POST" });
      renderBalance();
      showToast(`+${state.daily_bonus_amount} монет!`);
      tg?.HapticFeedback?.notificationOccurred("success");
    } catch (e) {
      showToast(e.message);
    }
  });
}

function readBet(inputId) {
  const val = parseInt(document.getElementById(inputId).value, 10);
  return Number.isFinite(val) && val > 0 ? val : 0;
}

function setupSlots() {
  document.getElementById("slots-play").addEventListener("click", async () => {
    const bet = readBet("slots-bet");
    if (!bet) return showToast("Введите ставку");
    const btn = document.getElementById("slots-play");
    btn.disabled = true;
    const resultEl = document.getElementById("slots-result");
    resultEl.textContent = "";
    resultEl.className = "result";
    try {
      const data = await api("/api/game/slots", {
        method: "POST",
        body: JSON.stringify({ bet }),
      });
      data.reels.forEach((symbol, i) => {
        document.getElementById(`reel-${i}`).textContent = SYMBOL_EMOJI[symbol];
      });
      state.balance = data.balance;
      renderBalance();
      if (data.payout > 0) {
        resultEl.textContent = `Выигрыш: +${data.payout} (x${data.multiplier})`;
        resultEl.className = "result win";
        tg?.HapticFeedback?.notificationOccurred("success");
      } else {
        resultEl.textContent = "Не повезло, попробуйте ещё";
        resultEl.className = "result lose";
        tg?.HapticFeedback?.notificationOccurred("error");
      }
    } catch (e) {
      showToast(e.message);
    } finally {
      btn.disabled = false;
    }
  });
}

function setupDice() {
  document.querySelectorAll("#dice-picker button").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#dice-picker button").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      diceGuess = parseInt(btn.dataset.n, 10);
    });
  });
  document.querySelector("#dice-picker button").classList.add("active");

  document.getElementById("dice-play").addEventListener("click", async () => {
    const bet = readBet("dice-bet");
    if (!bet) return showToast("Введите ставку");
    const btn = document.getElementById("dice-play");
    btn.disabled = true;
    const resultEl = document.getElementById("dice-result");
    resultEl.textContent = "";
    resultEl.className = "result";
    try {
      const data = await api("/api/game/dice", {
        method: "POST",
        body: JSON.stringify({ bet, guess: diceGuess }),
      });
      const faces = ["", "⚀", "⚁", "⚂", "⚃", "⚄", "⚅"];
      document.getElementById("dice-face").textContent = faces[data.result];
      state.balance = data.balance;
      renderBalance();
      if (data.payout > 0) {
        resultEl.textContent = `Выпало ${data.result}. Выигрыш: +${data.payout} (x${data.multiplier})`;
        resultEl.className = "result win";
        tg?.HapticFeedback?.notificationOccurred("success");
      } else {
        resultEl.textContent = `Выпало ${data.result}. Не угадали`;
        resultEl.className = "result lose";
        tg?.HapticFeedback?.notificationOccurred("error");
      }
    } catch (e) {
      showToast(e.message);
    } finally {
      btn.disabled = false;
    }
  });
}

function setupCoinflip() {
  document.querySelectorAll(".coin-picker button").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".coin-picker button").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      coinChoice = btn.dataset.c;
    });
  });

  document.getElementById("coinflip-play").addEventListener("click", async () => {
    const bet = readBet("coinflip-bet");
    if (!bet) return showToast("Введите ставку");
    const btn = document.getElementById("coinflip-play");
    btn.disabled = true;
    const resultEl = document.getElementById("coinflip-result");
    resultEl.textContent = "";
    resultEl.className = "result";
    try {
      const data = await api("/api/game/coinflip", {
        method: "POST",
        body: JSON.stringify({ bet, choice: coinChoice }),
      });
      document.getElementById("coin").textContent = data.result === "heads" ? "🪙" : "🥮";
      state.balance = data.balance;
      renderBalance();
      const resultLabel = data.result === "heads" ? "Орёл" : "Решка";
      if (data.payout > 0) {
        resultEl.textContent = `${resultLabel}! Выигрыш: +${data.payout} (x${data.multiplier})`;
        resultEl.className = "result win";
        tg?.HapticFeedback?.notificationOccurred("success");
      } else {
        resultEl.textContent = `${resultLabel}. Не повезло`;
        resultEl.className = "result lose";
        tg?.HapticFeedback?.notificationOccurred("error");
      }
    } catch (e) {
      showToast(e.message);
    } finally {
      btn.disabled = false;
    }
  });
}

async function loadShop() {
  const items = await api("/api/shop");
  const container = document.getElementById("shop-items");
  container.innerHTML = "";
  items.forEach((item) => {
    const row = document.createElement("div");
    row.className = "shop-item";
    row.innerHTML = `
      <div>
        <div class="shop-item-title">${item.title}</div>
        <div class="shop-item-desc">${item.description}</div>
      </div>
      <button class="shop-buy" ${item.owned ? "disabled" : ""}>${item.owned ? "Куплено" : `⭐ ${item.stars}`}</button>
    `;
    const buyBtn = row.querySelector(".shop-buy");
    if (!item.owned) {
      buyBtn.addEventListener("click", async () => {
        buyBtn.disabled = true;
        try {
          const { link } = await api("/api/shop/buy", {
            method: "POST",
            body: JSON.stringify({ item_id: item.id }),
          });
          tg.openInvoice(link, async (status) => {
            if (status === "paid") {
              showToast("Покупка прошла успешно!");
              await refreshMe();
              await loadShop();
            } else {
              buyBtn.disabled = false;
            }
          });
        } catch (e) {
          showToast(e.message);
          buyBtn.disabled = false;
        }
      });
    }
    container.appendChild(row);
  });
}

function setupShop() {
  const modal = document.getElementById("shop-modal");
  document.getElementById("shop-btn").addEventListener("click", async () => {
    modal.classList.remove("hidden");
    await loadShop();
  });
  document.getElementById("shop-close").addEventListener("click", () => {
    modal.classList.add("hidden");
  });
}

(async function init() {
  if (!initData) {
    document.body.innerHTML = "<p style='padding:20px;color:#fff'>Откройте это приложение через Telegram.</p>";
    return;
  }
  setupTabs();
  setupBonus();
  setupSlots();
  setupDice();
  setupCoinflip();
  setupShop();
  try {
    await refreshMe();
  } catch (e) {
    showToast(e.message);
  }
})();
