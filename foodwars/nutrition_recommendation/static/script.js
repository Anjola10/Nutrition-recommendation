function escapeHtml(str) {
  if (str == null || str === "") return "";
  const d = document.createElement("div");
  d.textContent = str;
  return d.innerHTML;
}

const NUTRITION_FUN_FACTS = [
  "Roughly 60% of your body is water — even mild dehydration can affect focus and mood.",
  "Fiber feeds your gut microbiome, not just you — diverse plants mean happier digestion.",
  "Protein has a higher thermic effect than carbs or fat: digesting it burns a bit more energy.",
  "Sleep loss can bump up ghrelin (hunger hormone) the next day — rest is part of nutrition.",
  "Vitamin D is unique: your skin can make it from sunlight, not only from food.",
  "The classic “5 a day” fruit and veg goal came from public health campaigns — and it still holds up.",
  "TDEE is an estimate: stress, sleep, and daily steps all nudge your real burn up or down.",
  "Strength training raises resting metabolism over time — muscle is metabolically “expensive” to maintain.",
  "A short walk after a meal can smooth blood-sugar spikes for many people.",
  "Tomatoes contain lycopene, which is easier to absorb when cooked — sauce counts.",
  "Nigerian stews often build flavor from slow-cooked tomatoes and spices, not only salt and oil.",
  "Beans and rice together give a fuller amino-acid profile than either alone — a classic combo worldwide.",
  "Your brain uses about 20% of your resting calories — thinking is fuel-intensive.",
  "Iron from plant foods is absorbed better with vitamin C (think peppers with greens).",
  "“Low fat” on a label doesn’t always mean low calorie — sugar often fills the gap.",
  "Hydration needs rise with heat and exercise; thirst is a late signal for some athletes.",
  "Omega-3 fats support heart and brain health; fatty fish and some seeds are common sources.",
  "Meal timing matters less for most people than total intake and food quality across the week.",
  "Spices like turmeric and ginger have been studied for inflammation — they’re not magic, but they’re tasty.",
  "Eggs contain choline, which supports brain and liver function.",
  "Calcium isn’t only from dairy: leafy greens, tofu, and fortified foods can help too.",
  "Extreme cuts in calories can lower BMR — sustainable deficits usually win long term.",
  "Mindful eating (noticing taste and fullness) is linked to better portion awareness in some studies.",
  "Dark leafy greens pack magnesium, folate, and fiber per calorie — a nutritional bargain.",
  "Caffeine can slightly raise metabolic rate; tolerance builds, so effects aren’t forever.",
  "Batch-cooking grains and proteins on Sunday saves decisions on busy weekdays.",
  "Jollof’s depth often comes from reducing tomatoes and layering spices — umami without huge portions.",
  "Yogurt can deliver probiotics; look for “live cultures” if that’s your goal.",
  "Frozen vegetables are often as nutritious as fresh — they’re picked and frozen at peak ripeness.",
  "Consistency beats perfection: one off-day doesn’t undo a week of solid choices.",
];

let funFactTimer = null;
let funFactOrder = [];
let funFactIdx = 0;

function shuffleFacts() {
  funFactOrder = [...NUTRITION_FUN_FACTS];
  for (let i = funFactOrder.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [funFactOrder[i], funFactOrder[j]] = [funFactOrder[j], funFactOrder[i]];
  }
  funFactIdx = 0;
}

function showNextFunFact() {
  const el = document.getElementById("fun-fact");
  const wrap = document.getElementById("fun-fact-wrap");
  if (!el || !wrap) return;
  if (!funFactOrder.length) shuffleFacts();
  wrap.classList.add("fun-fact--fade");
  setTimeout(() => {
    el.textContent = funFactOrder[funFactIdx % funFactOrder.length];
    funFactIdx += 1;
    wrap.classList.remove("fun-fact--fade");
  }, 200);
}

function startFunFactRotation() {
  stopFunFactRotation();
  shuffleFacts();
  showNextFunFact();
  funFactTimer = window.setInterval(showNextFunFact, 4500);
}

function stopFunFactRotation() {
  if (funFactTimer != null) {
    clearInterval(funFactTimer);
    funFactTimer = null;
  }
}

function toast(message, type = "success") {
  const root = document.getElementById("toast-root");
  if (!root) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  root.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

function pctClass(p) {
  if (p >= 70) return "match-high";
  if (p >= 50) return "match-mid";
  return "match-low";
}

function difficultyChipClass(d) {
  const x = (d || "").toLowerCase();
  if (x === "beginner") return "chip chip--beginner";
  if (x === "advanced") return "chip chip--advanced";
  return "chip chip--intermediate";
}

function exerciseEmoji(category) {
  const c = (category || "").toLowerCase();
  if (c === "cardio") return "🏃";
  if (c === "strength") return "💪";
  if (c === "flexibility") return "🧘";
  if (c === "balance") return "⚖️";
  return "✨";
}

function formatLines(text, listTag = "ul") {
  const lines = String(text || "")
    .split(/\r?\n/)
    .map((line) => line.replace(/^\s*\d+\.\s*/, "").trim())
    .filter(Boolean);
  if (!lines.length) return "";
  const items = lines.map((line) => `<li>${escapeHtml(line)}</li>`).join("");
  return listTag === "ol" ? `<ol class="detail-list">${items}</ol>` : `<ul class="detail-list">${items}</ul>`;
}

function mealCard(row) {
  const f = row.food;
  const pct = Math.round((row.hybrid_score || 0) * 100);
  const barClass = pctClass(pct);
  const wrap = document.createElement("article");
  wrap.className = "meal-card";
  wrap.dataset.meal = (f.meal_type || "snack").toLowerCase();

  wrap.innerHTML = `
    <button type="button" class="meal-card__top" aria-expanded="false">
      <div class="meal-card__title-row">
        <h3 class="meal-card__title">${escapeHtml(f.name)}</h3>
        <span class="meal-card__kcal">${Math.round(f.calories)} kcal</span>
      </div>
      <div class="meal-macros">
        <span class="macro-pill"><span>P</span>${Math.round(f.protein_g)}g</span>
        <span class="macro-pill"><span>C</span>${Math.round(f.carbs_g)}g</span>
        <span class="macro-pill"><span>F</span>${Math.round(f.fat_g)}g</span>
        <span class="macro-pill"><span>Fb</span>${Math.round(f.fiber_g)}g</span>
      </div>
      <div class="match-row">
        <span class="match-label">Match</span>
        <div class="match-bar"><div class="${barClass}" style="width:${pct}%"></div></div>
        <span class="match-pct">${pct}%</span>
      </div>
    </button>
    <div class="meal-card__body">
      <div class="meal-card__body-inner">
        <p class="meal-card__desc">${escapeHtml(f.description || "No description.")}</p>
        <div class="detail-block">
          <h4 class="detail-block__title">Ingredients</h4>
          ${formatLines(f.ingredients, "ul")}
        </div>
        <div class="detail-block">
          <h4 class="detail-block__title">Recipe</h4>
          ${formatLines(f.recipe_steps, "ol")}
        </div>
        <button type="button" class="btn btn-primary log-meal-btn" data-food="${f.id}" data-cal="${f.calories}">Log this meal</button>
      </div>
    </div>
  `;

  const topBtn = wrap.querySelector(".meal-card__top");
  topBtn.addEventListener("click", () => {
    const open = wrap.classList.toggle("expanded");
    topBtn.setAttribute("aria-expanded", open ? "true" : "false");
  });

  wrap.querySelector(".log-meal-btn").addEventListener("click", async (e) => {
    e.stopPropagation();
    const btn = wrap.querySelector(".log-meal-btn");
    if (btn.disabled || btn.dataset.logged === "1") return;

    btn.disabled = true;
    const prevLabel = btn.textContent;
    btn.textContent = "Saving…";

    const foodId = parseInt(btn.dataset.food, 10);
    const cal = parseFloat(btn.dataset.cal);
    const body = {
      log_date: new Date().toISOString().slice(0, 10),
      food_id: foodId,
      calories_consumed: cal,
    };
    try {
      const res = await fetch("/user/progress/log-meal", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (res.ok) {
        btn.textContent = "Logged";
        btn.dataset.logged = "1";
        btn.classList.add("btn--logged");
        btn.disabled = true;
        toast("Meal logged — nice one.", "success");
        updateCalorieBarFromLog(cal);
      } else {
        btn.disabled = false;
        btn.textContent = prevLabel;
        toast("Could not log meal", "error");
      }
    } catch {
      btn.disabled = false;
      btn.textContent = prevLabel;
      toast("Could not log meal", "error");
    }
  });
  return wrap;
}

function exerciseCard(row) {
  const ex = row.exercise;
  const el = document.createElement("article");
  el.className = "ex-card";
  el.innerHTML = `
    <div class="ex-card__head">
      <div class="ex-card__icon" aria-hidden="true">${exerciseEmoji(ex.category)}</div>
      <div>
        <h3 class="ex-card__title">${escapeHtml(ex.name)}</h3>
        <p class="ex-card__meta">${escapeHtml(ex.category)} · ~${Math.round(ex.calories_burned_per_hour)} kcal/hour</p>
        <span class="${difficultyChipClass(ex.difficulty)}">${escapeHtml(ex.difficulty)}</span>
      </div>
    </div>
    <div class="ex-card__details">
      <div class="detail-block">
        <h4 class="detail-block__title">Sets / Reps</h4>
        <p class="detail-block__text">${escapeHtml(ex.sets_reps || "See coach guidance.")}</p>
      </div>
      <div class="detail-block">
        <h4 class="detail-block__title">Instructions</h4>
        ${formatLines(ex.instructions, "ol")}
      </div>
    </div>
    <button type="button" class="btn btn-primary log-ex-btn" data-ex="${ex.id}">Log workout</button>
  `;
  el.querySelector(".log-ex-btn").addEventListener("click", async () => {
    const btn = el.querySelector(".log-ex-btn");
    if (btn.disabled || btn.dataset.logged === "1") return;

    btn.disabled = true;
    const prevLabel = btn.textContent;
    btn.textContent = "Saving…";

    const exerciseId = parseInt(btn.dataset.ex, 10);
    const body = {
      log_date: new Date().toISOString().slice(0, 10),
      exercise_id: exerciseId,
      duration_minutes: 60,
    };
    try {
      const res = await fetch("/user/progress/log-exercise", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (res.ok) {
        btn.textContent = "Logged";
        btn.dataset.logged = "1";
        btn.classList.add("btn--logged");
        btn.disabled = true;
        toast("Workout logged", "success");
      } else {
        btn.disabled = false;
        btn.textContent = prevLabel;
        toast("Could not log exercise", "error");
      }
    } catch {
      btn.disabled = false;
      btn.textContent = prevLabel;
      toast("Could not log exercise", "error");
    }
  });
  return el;
}

function bindTabsOnce() {
  const container = document.querySelector(".tabs--segment");
  if (!container || container.dataset.bound === "1") return;
  container.dataset.bound = "1";
  container.addEventListener("click", (e) => {
    const tab = e.target.closest(".tab");
    if (!tab || !container.contains(tab)) return;
    const key = tab.dataset.tab;
    container.querySelectorAll(".tab").forEach((t) => {
      const on = t === tab;
      t.classList.toggle("active", on);
      t.setAttribute("aria-selected", on ? "true" : "false");
    });
    document.querySelectorAll(".tab-panel").forEach((p) => {
      p.classList.toggle("hidden", p.dataset.panel !== key);
    });
  });
}

async function loadDashboardRecommendations() {
  const overlay = document.getElementById("rec-loading-overlay");
  const section = document.getElementById("rec-section");
  const err = document.getElementById("rec-error");
  if (!section) return;

  if (overlay) {
    overlay.classList.remove("hidden");
    startFunFactRotation();
  }

  try {
    const res = await fetch("/user/recommendations", { credentials: "same-origin" });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.error || "Failed to load");
    }

    stopFunFactRotation();
    if (overlay) {
      overlay.classList.add("hidden");
    }

    section.classList.remove("hidden");
    if (err) {
      err.classList.add("hidden");
    }

    if (data.bmi != null) {
      const bmiEl = document.getElementById("metric-bmi");
      if (bmiEl) bmiEl.textContent = data.bmi.toFixed(1);
    }
    if (data.tdee != null) {
      const t = document.getElementById("metric-tdee");
      if (t) t.innerHTML = `${Math.round(data.tdee)} <span class="metric-card__unit">kcal</span>`;
    }
    if (data.dcr != null) {
      const d = document.getElementById("metric-dcr");
      if (d) d.innerHTML = `${Math.round(data.dcr)} <span class="metric-card__unit">kcal</span>`;
    }

    ["breakfast", "lunch", "dinner", "snack"].forEach((mt) => {
      const panel = document.querySelector(`[data-panel="${mt}"]`);
      if (!panel) return;
      panel.innerHTML = "";
      const rows = (data.meals_by_type && data.meals_by_type[mt]) || [];
      const grid = document.createElement("div");
      grid.className = "grid cards";
      rows.forEach((r) => grid.appendChild(mealCard(r)));
      panel.appendChild(grid);
    });

    const exRoot = document.getElementById("exercise-cards");
    if (exRoot) {
      exRoot.innerHTML = "";
      (data.exercises || []).forEach((r) => exRoot.appendChild(exerciseCard(r)));
    }

    bindTabsOnce();
  } catch (e) {
    stopFunFactRotation();
    if (overlay) overlay.classList.add("hidden");
    if (err) {
      err.textContent = e.message || "Something went wrong";
      err.classList.remove("hidden");
    }
  }
}

function initCalorieBar() {
  const dcr = parseFloat(window.__PROFILE_DCR__ || "0");
  const base = parseFloat(window.__TODAY_CONSUMED__ || "0");
  const fill = document.getElementById("cal-bar-fill");
  const bar = document.getElementById("cal-bar");
  const label = document.getElementById("cal-bar-label");
  if (!fill || !bar || !dcr) return;
  const pct = Math.min(100, (base / dcr) * 100);
  fill.style.width = `${pct}%`;
  if (label) {
    label.textContent = `${Math.round(base)} / ${Math.round(dcr)} kcal logged today`;
  }
  bar.classList.toggle("over", base > dcr);
}

function updateCalorieBarFromLog(delta) {
  window.__TODAY_CONSUMED__ = parseFloat(window.__TODAY_CONSUMED__ || "0") + delta;
  initCalorieBar();
}

function loadTodayCalories() {
  initCalorieBar();
}

const params = new URLSearchParams(window.location.search);
if (params.get("msg")) {
  toast(params.get("msg"), "success");
}
