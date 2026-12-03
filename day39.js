const API_BASE = (typeof window !== "undefined" &&
  typeof window.SMP_API_BASE === "string")
  ? window.SMP_API_BASE.replace(/\/$/, "")
  : "";

const LAST_NAME_KEY = "smp_last_name";

const getLocalDateString = (date = new Date()) => {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
};

const readErrorDetail = async (response) => {
  try {
    const body = await response.json();
    if (typeof body?.detail === "string") return body.detail;
    if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
      return body.detail[0].msg;
    }
  } catch {
    // Ignore non-JSON error responses.
  }
  return `Request failed (HTTP ${response.status})`;
};

const submitCheckIn = async (payload) => {
  const response = await fetch(`${API_BASE}/api/checkins`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  if (!response.ok) {
    const detail = await readErrorDetail(response);
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  return response.json();
};

const fetchTodayStatus = async (name, checkinDate) => {
  const params = new URLSearchParams({ name, checkin_date: checkinDate });
  const response = await fetch(`${API_BASE}/api/checkins/today?${params}`);
  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }
  return response.json();
};

const form = typeof document === "undefined" ? null : document.querySelector("#d4form");
const nameInput = typeof document === "undefined" ? null : document.querySelector("#d4name");
const sleepInput = typeof document === "undefined" ? null : document.querySelector("#d4sleep");
const waterInput = typeof document === "undefined" ? null : document.querySelector("#d4water");
const stepsInput = typeof document === "undefined" ? null : document.querySelector("#d4steps");
const submitBtn = typeof document === "undefined" ? null : document.querySelector("#d4submit");
const resultEl = typeof document === "undefined" ? null : document.querySelector("#d4result");
const statusBanner = typeof document === "undefined" ? null : document.querySelector("#todayStatus");
const todayBadge = typeof document === "undefined" ? null : document.querySelector("#todayBadge");

const setActivityInputsDisabled = (disabled) => {
  if (sleepInput) sleepInput.disabled = disabled;
  if (waterInput) waterInput.disabled = disabled;
  if (stepsInput) stepsInput.disabled = disabled;
  if (submitBtn) {
    submitBtn.disabled = disabled;
    submitBtn.textContent = disabled ? "Already Logged Today" : "Submit Check-In";
  }
};

const renderTodayStatus = (statusData) => {
  if (!statusBanner) return;
  if (!statusData?.logged || !statusData.checkin) {
    statusBanner.classList.remove("visible");
    statusBanner.innerHTML = "";
    setActivityInputsDisabled(false);
    return;
  }

  const c = statusData.checkin;
  const goalLabel = c.hit_goal ? "Goal HIT" : "Goal MISS";
  statusBanner.innerHTML = "";

  const text = document.createElement("span");
  text.textContent =
    `Today's check-in (${c.checkin_date}) is already logged for ${c.name}: ` +
    `${c.sleep}h sleep, ${c.water} glasses, ${c.steps.toLocaleString()} steps (${goalLabel}). `;

  const link = document.createElement("a");
  link.href = `/weekly?name=${encodeURIComponent(c.name)}`;
  link.textContent = "View Weekly SMP Tracker";

  statusBanner.append(text, link);
  statusBanner.classList.add("visible");
  setActivityInputsDisabled(true);
};

const refreshTodayCheckIn = async () => {
  if (!nameInput) return;
  const name = nameInput.value.trim();
  if (!name) {
    renderTodayStatus({ logged: false });
    return;
  }

  try {
    const statusData = await fetchTodayStatus(name, getLocalDateString());
    renderTodayStatus(statusData);
  } catch (error) {
    console.error(error);
  }
};

if (todayBadge) {
  todayBadge.textContent = getLocalDateString();
}

if (nameInput && typeof localStorage !== "undefined") {
  const savedName = localStorage.getItem(LAST_NAME_KEY);
  if (savedName) {
    nameInput.value = savedName;
    refreshTodayCheckIn();
  }
}

let statusCheckTimer = null;
nameInput?.addEventListener("input", () => {
  clearTimeout(statusCheckTimer);
  statusCheckTimer = setTimeout(refreshTodayCheckIn, 300);
});
nameInput?.addEventListener("blur", refreshTodayCheckIn);

form?.addEventListener("submit", async (event) => {
  event.preventDefault();

  const sleepValue = sleepInput.value;
  const waterValue = waterInput.value;
  const stepsValue = stepsInput.value;
  const payload = {
    name: nameInput.value.trim(),
    sleep: Number(sleepValue),
    water: Number(waterValue),
    steps: Number(stepsValue),
    checkin_date: getLocalDateString()
  };

  if (!payload.name || sleepValue === "" || waterValue === "" || stepsValue === "" ||
      !Number.isFinite(payload.sleep) ||
      !Number.isInteger(payload.water) || !Number.isInteger(payload.steps)) {
    resultEl.textContent = "All fields are required.";
    resultEl.style.color = "#ff7b72";
    return;
  }

  resultEl.textContent = "Saving...";
  resultEl.style.color = "#a5d6ff";

  try {
    const response = await submitCheckIn(payload);
    const stored = response.stored;
    if (typeof localStorage !== "undefined") {
      localStorage.setItem(LAST_NAME_KEY, stored.name);
    }
    resultEl.textContent = `Saved ${stored.name} for ${stored.checkin_date}. Goal: ${stored.hit_goal ? "HIT" : "MISS"}.`;
    resultEl.style.color = stored.hit_goal ? "#4ecca3" : "#f5a623";
    sleepInput.value = "";
    waterInput.value = "";
    stepsInput.value = "";
    renderTodayStatus({ logged: true, checkin: stored });
  } catch (error) {
    if (error.status) {
      resultEl.textContent = error.message;
      if (error.status === 409) {
        refreshTodayCheckIn();
      }
    } else {
      resultEl.textContent = "Could not connect to the API. Is Uvicorn running?";
    }
    resultEl.style.color = "#ff7b72";
    console.error(error);
  }
});
