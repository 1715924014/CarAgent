const CarAgentDashboard = (() => {
  const defaultVehicleState = {
    speed_kph: 0,
    gear: "P",
    driver_present: true,
    network_available: true,
    cabin_temperature_c: 26,
    hvac_temperature_c: 26,
    hvac_fan_speed: 2,
    passenger_window_percent: 0,
    media: "",
    navigation_target: "",
    tire_pressure_alert: false,
    rear_left_tire_kpa: 230,
  };

  const labels = {
    speed_kph: "车速",
    gear: "挡位",
    network_available: "网络",
    hvac_temperature_c: "空调",
    passenger_window_percent: "副驾车窗",
    media: "媒体",
    navigation_target: "导航",
    tire_pressure_alert: "胎压警报",
  };

  const state = {
    sessionId: null,
    pendingConfirmation: false,
    vehicleState: { ...defaultVehicleState },
    lastResponse: {},
  };

  const el = {};

  function init() {
    cacheElements();
    bindEvents();
    renderVehicleState();
    renderInspector();
    loadRuntimeConfig();
    appendMessage("agent", "控制台已连接。可以从预设命令开始，也可以直接输入一句车内语音命令。");
  }

  function cacheElements() {
    el.sessionBadge = document.getElementById("sessionBadge");
    el.dialogueBadge = document.getElementById("dialogueBadge");
    el.modeBadge = document.getElementById("modeBadge");
    el.chatForm = document.getElementById("chatForm");
    el.chatInput = document.getElementById("chatInput");
    el.chatLog = document.getElementById("chatLog");
    el.confirmButton = document.getElementById("confirmButton");
    el.presetGrid = document.getElementById("presetGrid");
    el.speedInput = document.getElementById("speedInput");
    el.networkSelect = document.getElementById("networkSelect");
    el.stateGrid = document.getElementById("stateGrid");
    el.timeline = document.getElementById("timeline");
    el.errorLine = document.getElementById("errorLine");
    el.responseInspector = document.getElementById("responseInspector");
    el.windowFill = document.getElementById("windowFill");
    el.tempReadout = document.getElementById("tempReadout");
    el.flowNodes = [...document.querySelectorAll(".flow-node")];
  }

  function bindEvents() {
    el.chatForm.addEventListener("submit", (event) => {
      event.preventDefault();
      const text = el.chatInput.value.trim();
      if (text) {
        sendTurn(text, false);
      }
    });

    el.confirmButton.addEventListener("click", () => {
      sendTurn("确认", true);
    });

    el.presetGrid.addEventListener("click", (event) => {
      const button = event.target.closest("button[data-text]");
      if (!button) {
        return;
      }
      if (button.dataset.speed) {
        el.speedInput.value = button.dataset.speed;
      }
      sendTurn(button.dataset.text, false);
    });

    el.speedInput.addEventListener("input", syncVehicleControls);
    el.networkSelect.addEventListener("change", syncVehicleControls);
  }

  function syncVehicleControls() {
    state.vehicleState.speed_kph = Number(el.speedInput.value || 0);
    state.vehicleState.network_available = el.networkSelect.value === "true";
    renderVehicleState();
  }

  async function sendTurn(text, confirmed) {
    setError("");
    resetFlow();
    resetTimeline();
    appendMessage("user", text);
    el.chatInput.value = "";
    el.confirmButton.disabled = true;
    el.confirmButton.classList.remove("ready");

    try {
      await playStream(text, confirmed);
      const response = await postChat(text, confirmed);
      applyResponse(response);
      appendMessage("agent", response.message);
    } catch (error) {
      setError(error.message || "请求失败，请确认 FastAPI 服务正在运行。");
    }
  }

  async function loadRuntimeConfig() {
    try {
      const response = await fetch("/runtime/config");
      if (!response.ok) {
        return;
      }
      const config = await response.json();
      const keyState = config.api_key_configured ? "key:on" : "key:off";
      el.modeBadge.textContent = `mode: ${config.agent_mode} / ${config.model} / ${keyState}`;
    } catch {
      el.modeBadge.textContent = "mode: unknown";
    }
  }

  async function postChat(text, confirmed) {
    const payload = {
      session_id: state.sessionId,
      text,
      user_confirmed: confirmed,
      vehicle_state: buildVehiclePayload(),
    };
    const response = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      throw new Error(`POST /chat failed: ${response.status}`);
    }
    return response.json();
  }

  async function playStream(text, confirmed) {
    const payload = {
      session_id: state.sessionId,
      text,
      user_confirmed: confirmed,
      vehicle_state: buildVehiclePayload(),
    };
    const response = await fetch("/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok || !response.body) {
      addTimeline("error", `stream ${response.status}`);
      return;
    }
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) {
        break;
      }
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";
      parts.forEach(parseSseBlock);
    }
    if (buffer.trim()) {
      parseSseBlock(buffer);
    }
  }

  function parseSseBlock(block) {
    const eventLine = block.split("\n").find((line) => line.startsWith("event:"));
    const dataLine = block.split("\n").find((line) => line.startsWith("data:"));
    const event = eventLine ? eventLine.slice(6).trim() : "message";
    let message = "";
    if (dataLine) {
      try {
        message = JSON.parse(dataLine.slice(5).trim()).message || "";
      } catch {
        message = dataLine.slice(5).trim();
      }
    }
    addTimeline(event, message || event);
    highlightFlow(event);
  }

  function buildVehiclePayload() {
    return {
      speed_kph: Number(el.speedInput.value || state.vehicleState.speed_kph || 0),
      network_available: el.networkSelect.value === "true",
      hvac_temperature_c: state.vehicleState.hvac_temperature_c,
      passenger_window_percent: state.vehicleState.passenger_window_percent,
      media: state.vehicleState.media,
      navigation_target: state.vehicleState.navigation_target,
      tire_pressure_alert: state.vehicleState.tire_pressure_alert,
      rear_left_tire_kpa: state.vehicleState.rear_left_tire_kpa,
    };
  }

  function applyResponse(response) {
    state.sessionId = response.session_id;
    state.pendingConfirmation = response.pending_confirmation;
    state.vehicleState = { ...defaultVehicleState, ...response.vehicle_state };
    state.lastResponse = response;
    el.sessionBadge.textContent = `session: ${state.sessionId.slice(0, 8)}`;
    el.dialogueBadge.textContent =
      `state: ${response.dialogue_state} / need: ${response.need_category || "unknown"} / ` +
      `strategy: ${response.response_strategy || "unknown"} / planner: ${response.planner_source || "unknown"}`;
    el.confirmButton.disabled = !state.pendingConfirmation;
    el.confirmButton.classList.toggle("ready", state.pendingConfirmation);
    el.speedInput.value = state.vehicleState.speed_kph;
    el.networkSelect.value = String(state.vehicleState.network_available);
    renderVehicleState();
    renderInspector();
  }

  function renderVehicleState() {
    const values = {
      speed_kph: `${state.vehicleState.speed_kph} km/h`,
      gear: state.vehicleState.gear,
      network_available: state.vehicleState.network_available ? "可用" : "不可用",
      hvac_temperature_c: `${state.vehicleState.hvac_temperature_c} 度`,
      passenger_window_percent: `${state.vehicleState.passenger_window_percent}%`,
      media: state.vehicleState.media || "未播放",
      navigation_target: state.vehicleState.navigation_target || "未设置",
      tire_pressure_alert: state.vehicleState.tire_pressure_alert ? "有警报" : "正常",
    };
    el.stateGrid.innerHTML = Object.entries(values)
      .map(([key, value]) => `<div><dt>${labels[key]}</dt><dd>${value}</dd></div>`)
      .join("");
    el.windowFill.style.setProperty("--window-open", `${state.vehicleState.passenger_window_percent}%`);
    el.tempReadout.textContent = `${state.vehicleState.hvac_temperature_c}C`;
  }

  function renderInspector() {
    el.responseInspector.textContent = JSON.stringify(state.lastResponse, null, 2);
  }

  function appendMessage(role, text) {
    const message = document.createElement("div");
    message.className = `message ${role}`;
    message.textContent = text;
    el.chatLog.appendChild(message);
    el.chatLog.scrollTop = el.chatLog.scrollHeight;
  }

  function addTimeline(event, detail) {
    const row = document.createElement("div");
    row.className = "timeline-entry";
    row.innerHTML = `<strong>${event}</strong><span>${detail}</span>`;
    el.timeline.appendChild(row);
  }

  function resetTimeline() {
    el.timeline.innerHTML = "";
  }

  function highlightFlow(event) {
    const node = el.flowNodes.find((item) => item.dataset.event === event);
    if (!node) {
      return;
    }
    el.flowNodes.forEach((item) => {
      if (item === node) {
        item.classList.add("active", "done");
      } else {
        item.classList.remove("active");
      }
    });
  }

  function resetFlow() {
    el.flowNodes.forEach((item) => item.classList.remove("active", "done"));
  }

  function setError(message) {
    el.errorLine.textContent = message;
  }

  return { init };
})();

document.addEventListener("DOMContentLoaded", CarAgentDashboard.init);
