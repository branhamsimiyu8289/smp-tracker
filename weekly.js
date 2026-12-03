const API_BASE = (typeof window !== "undefined" &&
  typeof window.SMP_API_BASE === "string")
  ? window.SMP_API_BASE.replace(/\/$/, "")
  : "";

const LAST_NAME_KEY = "smp_last_name";

const formatLocalDate = (date) => {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
};

const parseIsoDate = (isoDate) => {
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Date(year, month - 1, day);
};

const getMondayIso = (date = new Date()) => {
  const copy = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  const weekday = (copy.getDay() + 6) % 7;
  copy.setDate(copy.getDate() - weekday);
  return formatLocalDate(copy);
};

const shiftIsoDate = (isoDate, deltaDays) => {
  const date = parseIsoDate(isoDate);
  date.setDate(date.getDate() + deltaDays);
  return formatLocalDate(date);
};

const participantSelect = document.querySelector("#participantSelect");
const prevWeekBtn = document.querySelector("#prevWeekBtn");
const nextWeekBtn = document.querySelector("#nextWeekBtn");
const thisWeekBtn = document.querySelector("#thisWeekBtn");
const weekRangeLabel = document.querySelector("#weekRangeLabel");
const daysLoggedValue = document.querySelector("#daysLoggedValue");
const completionSub = document.querySelector("#completionSub");
const completionBar = document.querySelector("#completionBar");
const goalHitsValue = document.querySelector("#goalHitsValue");
const totalStepsValue = document.querySelector("#totalStepsValue");
const avgStepsSub = document.querySelector("#avgStepsSub");
const avgSleepValue = document.querySelector("#avgSleepValue");
const avgWaterSub = document.querySelector("#avgWaterSub");
const breakdownTitle = document.querySelector("#breakdownTitle");
const daysContainer = document.querySelector("#daysContainer");
const leaderboardContainer = document.querySelector("#leaderboardContainer");

const urlParams = new URLSearchParams(window.location.search);
let currentWeekStart = urlParams.get("week_start") || getMondayIso();
let selectedName = urlParams.get("name") ||
  (typeof localStorage !== "undefined" ? localStorage.getItem(LAST_NAME_KEY) : "") ||
  "";

const fetchWeeklyData = async (name, weekStart) => {
  const params = new URLSearchParams({ week_start: weekStart });
  if (name) {
    params.set("name", name);
  }
  const response = await fetch(`${API_BASE}/api/weekly?${params}`);
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  return response.json();
};

const renderParticipants = (participants, activeName) => {
  participantSelect.innerHTML = "";
  if (!participants.length) {
    const emptyOpt = document.createElement("option");
    emptyOpt.value = "";
    emptyOpt.textContent = "No check-ins recorded yet";
    participantSelect.appendChild(emptyOpt);
    participantSelect.disabled = true;
    return;
  }

  participantSelect.disabled = false;
  const known = new Set(participants.map((p) => p.toLowerCase()));
  if (activeName && !known.has(activeName.toLowerCase())) {
    const customOpt = document.createElement("option");
    customOpt.value = activeName;
    customOpt.textContent = activeName;
    participantSelect.appendChild(customOpt);
  }

  for (const participant of participants) {
    const option = document.createElement("option");
    option.value = participant;
    option.textContent = participant;
    if (activeName && participant.toLowerCase() === activeName.toLowerCase()) {
      option.selected = true;
    }
    participantSelect.appendChild(option);
  }
};

const renderSummary = (data) => {
  const s = data.summary;
  weekRangeLabel.textContent = `${data.week_start} to ${data.week_end}`;
  daysLoggedValue.textContent = `${s.days_logged} / ${s.days_in_week}`;
  completionSub.textContent = `${s.completion_rate}% weekly consistency`;
  completionBar.style.width = `${Math.min(100, s.completion_rate)}%`;
  goalHitsValue.textContent = `${s.goal_hits} / ${s.days_in_week}`;
  totalStepsValue.textContent = s.total_steps.toLocaleString();
  avgStepsSub.textContent = `${s.avg_steps.toLocaleString()} avg steps / logged day`;
  avgSleepValue.textContent = `${s.avg_sleep.toFixed(1)}h`;
  avgWaterSub.textContent = `${s.avg_water.toFixed(1)} glasses avg / logged day`;

  breakdownTitle.textContent = data.selected_name
    ? `7-Day Breakdown — ${data.selected_name}`
    : "7-Day Breakdown";
};

const renderDays = (data) => {
  daysContainer.innerHTML = "";
  const stepGoal = data.step_goal || 10000;

  for (const day of data.days) {
    const row = document.createElement("div");
    row.className = "day-row";

    const meta = document.createElement("div");
    meta.className = "day-meta";
    const dayNameEl = document.createElement("span");
    dayNameEl.className = "day-name";
    dayNameEl.textContent = day.day_name;
    const dateEl = document.createElement("span");
    dateEl.className = "day-date";
    dateEl.textContent = day.date;
    meta.append(dayNameEl, dateEl);

    const metrics = document.createElement("div");
    metrics.className = "day-metrics";
    const metricsText = document.createElement("div");
    metricsText.className = "metrics-text";

    const badge = document.createElement("span");
    badge.className = "badge";

    if (day.logged) {
      const sleepSpan = document.createElement("span");
      sleepSpan.textContent = `Sleep: ${day.sleep}h`;
      const waterSpan = document.createElement("span");
      waterSpan.textContent = `Water: ${day.water} glasses`;
      const stepsSpan = document.createElement("span");
      stepsSpan.textContent = `Steps: ${day.steps.toLocaleString()} / ${stepGoal.toLocaleString()}`;
      metricsText.append(sleepSpan, waterSpan, stepsSpan);

      const track = document.createElement("div");
      track.className = "progress-track";
      const fill = document.createElement("div");
      fill.className = "progress-fill";
      const pct = Math.min(100, Math.round((day.steps / stepGoal) * 100));
      fill.style.width = `${pct}%`;
      if (!day.hit_goal) {
        fill.style.background = "#f5a623";
      }
      track.appendChild(fill);
      metrics.append(metricsText, track);

      if (day.hit_goal) {
        badge.classList.add("badge-hit");
        badge.textContent = "GOAL HIT";
      } else {
        badge.classList.add("badge-miss");
        badge.textContent = "LOGGED";
      }
    } else {
      const emptySpan = document.createElement("span");
      emptySpan.className = "muted";
      emptySpan.textContent = "No check-in logged for this day.";
      metricsText.appendChild(emptySpan);
      metrics.appendChild(metricsText);

      badge.classList.add("badge-empty");
      badge.textContent = "NOT LOGGED";
    }

    row.append(meta, metrics, badge);
    daysContainer.appendChild(row);
  }
};

const renderLeaderboard = (data) => {
  leaderboardContainer.innerHTML = "";
  if (!data.leaderboard.length) {
    const msg = document.createElement("p");
    msg.className = "status-msg";
    msg.textContent = "No check-ins recorded for this week yet.";
    leaderboardContainer.appendChild(msg);
    return;
  }

  const table = document.createElement("table");
  const thead = document.createElement("thead");
  const headRow = document.createElement("tr");
  for (const label of ["Participant", "Days Logged", "10K Hits", "Total Steps", "Avg Sleep", "Avg Water"]) {
    const th = document.createElement("th");
    th.textContent = label;
    headRow.appendChild(th);
  }
  thead.appendChild(headRow);

  const tbody = document.createElement("tbody");
  for (const item of data.leaderboard) {
    const tr = document.createElement("tr");
    tr.className = "clickable";
    tr.title = `View ${item.name}'s weekly breakdown`;
    tr.addEventListener("click", () => {
      selectedName = item.name;
      if (typeof localStorage !== "undefined") {
        localStorage.setItem(LAST_NAME_KEY, selectedName);
      }
      loadWeekly();
    });

    const cells = [
      item.name,
      `${item.days_logged} / 7`,
      `${item.goal_hits}`,
      item.total_steps.toLocaleString(),
      `${item.avg_sleep.toFixed(1)}h`,
      `${item.avg_water.toFixed(1)}`
    ];
    for (const value of cells) {
      const td = document.createElement("td");
      td.textContent = value;
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
  }

  table.append(thead, tbody);
  leaderboardContainer.appendChild(table);
};

const loadWeekly = async () => {
  try {
    const data = await fetchWeeklyData(selectedName, currentWeekStart);
    currentWeekStart = data.week_start;
    if (data.selected_name) {
      selectedName = data.selected_name;
    }
    renderParticipants(data.participants, data.selected_name);
    renderSummary(data);
    renderDays(data);
    renderLeaderboard(data);
  } catch (error) {
    daysContainer.innerHTML = "";
    const msg = document.createElement("p");
    msg.className = "status-msg error";
    msg.textContent = "Could not load weekly SMP data. Is Uvicorn running?";
    daysContainer.appendChild(msg);
    console.error(error);
  }
};

participantSelect.addEventListener("change", () => {
  selectedName = participantSelect.value;
  if (selectedName && typeof localStorage !== "undefined") {
    localStorage.setItem(LAST_NAME_KEY, selectedName);
  }
  loadWeekly();
});

prevWeekBtn.addEventListener("click", () => {
  currentWeekStart = shiftIsoDate(currentWeekStart, -7);
  loadWeekly();
});

nextWeekBtn.addEventListener("click", () => {
  currentWeekStart = shiftIsoDate(currentWeekStart, 7);
  loadWeekly();
});

thisWeekBtn.addEventListener("click", () => {
  currentWeekStart = getMondayIso();
  loadWeekly();
});

loadWeekly();
