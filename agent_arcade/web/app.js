const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];

const views = {
  entry: $("#entryView"),
  lobby: $("#lobbyView"),
  game: $("#gameView"),
};

let catalog = [];
let selectedGameId = "monopoly";
let entrySettings = {};
let room = null;
let identity = null;
let pollTimer = null;
let actionBusy = false;
let actionErrorMessage = "";

const playerColors = ["#d74646", "#2855d9", "#0d9276", "#e8a317", "#9a55c5", "#e36b2c"];
const spaceColors = {
  brown: "#8b6547",
  lightblue: "#69b9d1",
  pink: "#d870a7",
  orange: "#e98a32",
  red: "#d74646",
  yellow: "#e8c63a",
  green: "#29936f",
  blue: "#315ab8",
};

function showView(name) {
  Object.entries(views).forEach(([key, element]) => {
    element.classList.toggle("hidden", key !== name);
  });
}

function gameMeta(gameId = selectedGameId) {
  return catalog.find((item) => item.id === gameId);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "请求失败");
  return data;
}

function settingValue(meta, key) {
  return entrySettings[key] ?? meta.default_settings[key];
}

function renderEntrySettings() {
  const meta = gameMeta();
  if (!meta) return;
  $("#selectedGameName").textContent = meta.name;
  $("#selectedGameDescription").textContent = meta.description;
  $("#settingsFields").innerHTML = meta.settings.map((setting) => {
    const selected = settingValue(meta, setting.key);
    return `<div class="setting-group" data-setting="${setting.key}">
      <span>${setting.label}</span>
      <div class="segmented">
        ${setting.options.map((option) => `<button type="button" data-value="${option.id}" class="${option.id === selected ? "active" : ""}">${option.name}</button>`).join("")}
      </div>
    </div>`;
  }).join("");
  $("#settingsFields").querySelectorAll("[data-setting]").forEach((group) => {
    group.querySelectorAll("[data-value]").forEach((button) => {
      button.onclick = () => {
        entrySettings[group.dataset.setting] = button.dataset.value;
        group.querySelectorAll("[data-value]").forEach((item) => item.classList.toggle("active", item === button));
      };
    });
  });
}

async function loadCatalog() {
  const data = await api("/api/games");
  catalog = data.games;
  entrySettings = { ...gameMeta()?.default_settings };
  renderEntrySettings();
}

function selectGame(gameId) {
  selectedGameId = gameId;
  entrySettings = { ...gameMeta(gameId)?.default_settings };
  $$(".game-option").forEach((button) => {
    button.classList.toggle("active", button.dataset.game === gameId);
  });
  renderEntrySettings();
}

function saveIdentity(result) {
  identity = {
    roomId: result.room_id,
    playerId: result.player_id,
    sessionToken: result.session_token,
  };
  room = result.room;
}

async function createRoom(event) {
  event.preventDefault();
  $("#entryError").textContent = "";
  try {
    const result = await api("/api/rooms", {
      method: "POST",
      body: JSON.stringify({
        game_id: selectedGameId,
        name: $("#playerName").value.trim() || "玩家",
        kind: "human",
        settings: entrySettings,
      }),
    });
    saveIdentity(result);
    render();
    startPolling();
  } catch (error) {
    $("#entryError").textContent = error.message;
  }
}

async function joinRoom() {
  $("#entryError").textContent = "";
  const code = $("#joinCode").value.trim().toUpperCase();
  if (!code) {
    $("#entryError").textContent = "请输入房间码";
    return;
  }
  try {
    const result = await api(`/api/rooms/${code}/join`, {
      method: "POST",
      body: JSON.stringify({
        name: $("#playerName").value.trim() || "玩家",
        kind: "human",
      }),
    });
    saveIdentity(result);
    render();
    startPolling();
  } catch (error) {
    $("#entryError").textContent = error.message;
  }
}

async function refreshRoom() {
  if (!identity || !room) return;
  try {
    room = await api(`/api/rooms/${identity.roomId}`);
    render();
  } catch (error) {
    actionErrorMessage = error.message;
    $("#actionError").textContent = actionErrorMessage;
  }
}

function startPolling() {
  clearInterval(pollTimer);
  pollTimer = setInterval(refreshRoom, 300);
}

async function postAuth(path, data = {}) {
  const result = await api(path, {
    method: "POST",
    body: JSON.stringify({
      player_id: identity.playerId,
      session_token: identity.sessionToken,
      expected_version: room.version,
      ...data,
    }),
  });
  room = result.room || result;
  render();
  return result;
}

function myRoomPlayer() {
  return room?.players.find((player) => player.id === identity?.playerId);
}

function myGamePlayer() {
  return room?.game?.players.find((player) => player.id === identity?.playerId);
}

async function toggleReady() {
  try {
    await postAuth(`/api/rooms/${room.room_id}/ready`, { ready: !myRoomPlayer()?.ready });
  } catch (error) {
    $("#lobbyStatus").textContent = error.message;
  }
}

async function startGame() {
  try {
    await postAuth(`/api/rooms/${room.room_id}/start`);
  } catch (error) {
    $("#lobbyStatus").textContent = error.message;
  }
}

async function configureRoom(settings) {
  try {
    await postAuth(`/api/rooms/${room.room_id}/configure`, { settings });
  } catch (error) {
    $("#lobbyStatus").textContent = error.message;
  }
}

async function leaveRoom() {
  if (!identity || !room) return;
  try {
    await postAuth(`/api/rooms/${room.room_id}/leave`);
  } catch (_) {
    // Returning to the platform should still work if the room was already removed.
  }
  identity = null;
  room = null;
  clearInterval(pollTimer);
  $("#roomMeta").classList.add("hidden");
  showView("entry");
}

function renderLobbySettings() {
  const meta = room.game_meta;
  const me = myRoomPlayer();
  $("#lobbySettings").innerHTML = meta.settings.map((setting) => {
    const selected = room.settings[setting.key];
    return `<div class="setting-group" data-setting="${setting.key}">
      <span>${setting.label}</span>
      <div class="segmented">
        ${setting.options.map((option) => `<button type="button" data-value="${option.id}" class="${option.id === selected ? "active" : ""}" ${me?.is_host ? "" : "disabled"}>${option.name}</button>`).join("")}
      </div>
    </div>`;
  }).join("");
  if (!me?.is_host) return;
  $("#lobbySettings").querySelectorAll("[data-setting]").forEach((group) => {
    group.querySelectorAll("[data-value]").forEach((button) => {
      button.onclick = () => configureRoom({
        ...room.settings,
        [group.dataset.setting]: button.dataset.value,
      });
    });
  });
}

function avatarSvg(player) {
  return `<svg aria-hidden="true"><use href="/assets/monopoly/avatars.svg#${player.avatar}"></use></svg>`;
}

function renderLobby() {
  $("#lobbyGameName").textContent = room.game_meta.name;
  $("#roomCode").textContent = room.room_id;
  renderLobbySettings();
  const bySeat = new Map(room.players.map((player) => [player.seat, player]));
  $("#seatGrid").innerHTML = Array.from({ length: room.capacity }, (_, seat) => {
    const player = bySeat.get(seat);
    if (!player) {
      return `<article class="seat empty"><div class="seat-avatar">+</div><div class="seat-info"><strong>空位</strong><small>等待玩家或 Agent</small></div></article>`;
    }
    return `<article class="seat ${player.ready ? "ready" : ""}">
      <div class="seat-avatar">${avatarSvg(player)}</div>
      <div class="seat-info">
        <strong>${escapeHtml(player.name)}${player.is_host ? " · 房主" : ""}</strong>
        <small>${player.kind === "agent" ? "Agent" : "玩家"} · ${player.ready ? "已准备" : "未准备"}</small>
      </div>
    </article>`;
  }).join("");
  const connected = room.players.filter((player) => player.connected);
  $("#lobbyStatus").textContent = connected.length < room.min_players
    ? `还需要 ${room.min_players - connected.length} 名玩家或 Agent`
    : room.can_start
      ? "所有选手已准备，可以开始"
      : `${connected.filter((player) => player.ready).length}/${connected.length} 已准备`;
  $("#readyButton").textContent = myRoomPlayer()?.ready ? "取消准备" : "准备";
  $("#startButton").classList.toggle("hidden", !myRoomPlayer()?.is_host);
  $("#startButton").disabled = !room.can_start;
}

function formatTime(seconds) {
  const value = Math.max(0, Math.ceil(seconds || 0));
  return `${Math.floor(value / 60)}:${String(value % 60).padStart(2, "0")}`;
}

function fighterSvg(player, color) {
  const actionClass = player.current_action ? `action-${player.current_action.type}` : "";
  return `<svg class="fighter ${actionClass}" style="--fighter-color:${color}" viewBox="0 0 220 360" aria-label="${escapeHtml(player.name)}">
    <circle class="skin" cx="112" cy="54" r="34"></circle>
    <path class="body-line" d="M109 92 L108 190 L73 278 M108 190 L151 278"></path>
    <path class="body-line" d="M107 116 L60 162 M108 118 L164 145"></path>
    <rect class="trunks" x="72" y="174" width="76" height="58" rx="8"></rect>
    <circle class="glove" cx="52" cy="166" r="23"></circle>
    <circle class="glove" cx="173" cy="145" r="23"></circle>
    <path class="body-line" d="M73 278 L58 331 M151 278 L169 331"></path>
  </svg>`;
}

function renderBoxing(game) {
  const players = game.players;
  const left = players[0];
  const right = players[1];
  const status = game.result
    ? game.result.winner_id
      ? `${players.find((player) => player.id === game.result.winner_id)?.name}获胜`
      : "平局"
    : "对战中";
  $("#gameStage").innerHTML = `<div class="boxing-stage">
    <div class="fighter-side left">
      <div class="fighter-info">
        <div class="fighter-name-row"><span>${escapeHtml(left.name)}</span><span>${left.hp}</span></div>
        <div class="health-track"><div class="health-fill ${left.hp <= 30 ? "low" : ""}" style="width:${left.hp}%"></div></div>
      </div>
      ${fighterSvg(left, playerColors[0])}
    </div>
    <div class="center-status">${status}<small>${formatTime(game.seconds_remaining)}</small></div>
    <div class="fighter-side right">
      <div class="fighter-info">
        <div class="fighter-name-row"><span>${escapeHtml(right.name)}</span><span>${right.hp}</span></div>
        <div class="health-track"><div class="health-fill ${right.hp <= 30 ? "low" : ""}" style="width:${right.hp}%"></div></div>
      </div>
      ${fighterSvg(right, playerColors[1])}
    </div>
  </div>`;
}

function boardDetail(space) {
  if (space.type === "property" || space.type === "railroad" || space.type === "utility") {
    if (space.owner_id) return `租金 $${space.rent} · ${space.houses || 0} 房`;
    return `售价 $${space.price}`;
  }
  return space.type;
}

function renderMonopoly(game) {
  const current = game.players.find((player) => player.id === game.current_player_id);
  $("#gameStage").innerHTML = `<div class="monopoly-stage">
    <div class="monopoly-summary">
      <div class="summary-cell"><span>轮次</span><strong>${game.round}/${game.max_rounds}</strong></div>
      <div class="summary-cell"><span>当前行动</span><strong>${escapeHtml(current?.name || "已结束")}</strong></div>
      <div class="summary-cell"><span>阶段</span><strong>${game.phase}</strong></div>
    </div>
    <div class="board-track">
      ${game.board.map((space, index) => {
        const tokens = game.players.filter((player) => !player.bankrupt && player.pos === index);
        const color = spaceColors[space.color] || "#788594";
        return `<article class="space" style="--space-color:${color}">
          <strong>${index}. ${escapeHtml(space.name)}</strong>
          <small>${escapeHtml(boardDetail(space))}</small>
          <div class="space-tokens">${tokens.map((player) => `<span class="token-dot" style="--token-color:${playerColors[player.seat % playerColors.length]}" title="${escapeHtml(player.name)}">${escapeHtml(player.name.slice(0, 1))}</span>`).join("")}</div>
        </article>`;
      }).join("")}
    </div>
    <div class="player-strip">
      ${game.players.map((player) => `<article class="player-stat" style="--player-color:${playerColors[player.seat % playerColors.length]}">
        <strong>${escapeHtml(player.name)}</strong>
        <small>现金 $${player.money} · 净资产 $${player.net_worth}</small>
      </article>`).join("")}
    </div>
    ${game.result ? `<div class="result-banner">${escapeHtml(game.result.rankings?.[0]?.name || "")}获胜</div>` : ""}
  </div>`;
}

function actionLabel(item, game) {
  const labels = {
    roll: "掷骰子",
    buy: "购买地产",
    pass: "放弃并拍卖",
    auction_bid: `出价 $${item.minimum}`,
    auction_pass: "退出拍卖",
    build: "建房",
    sell_house: "卖房",
    mortgage: "抵押",
    unmortgage: "赎回",
    pay_bail: "支付保释金",
    use_jail_card: "使用出狱卡",
    declare_bankruptcy: "宣告破产",
  };
  let label = item.label || labels[item.type] || item.type;
  if (item.property_id) {
    const property = game.board?.find((space) => space.id === item.property_id);
    if (property && !label.includes(property.name)) label += ` · ${property.name}`;
  }
  return label;
}

function actionPayload(item) {
  if (item.type === "auction_bid") return { amount: item.minimum };
  if (item.property_id) return { property_id: item.property_id };
  return {};
}

async function gameAction(item) {
  if (actionBusy) return;
  actionBusy = true;
  actionErrorMessage = "";
  $("#actionError").textContent = actionErrorMessage;
  renderActions(room.game);
  try {
    const result = await postAuth(`/api/rooms/${room.room_id}/action`, {
      action: item.type,
      payload: actionPayload(item),
      request_id: `${identity.playerId}-${Date.now()}-${item.type}`,
    });
    if (result.action_feedback) {
      $("#gameStatus").textContent = result.action_feedback.summary;
    }
  } catch (error) {
    actionErrorMessage = error.message;
    await refreshRoom();
  } finally {
    actionBusy = false;
    renderActions(room?.game);
    if (actionErrorMessage) $("#actionError").textContent = actionErrorMessage;
  }
}

function renderActions(game) {
  if (!game) return;
  const me = myGamePlayer();
  const legal = me?.legal_actions || [];
  if (room.game_id === "boxing") {
    const definitions = [
      { type: "jab", label: "直拳" },
      { type: "uppercut", label: "上勾拳" },
      { type: "guard", label: "防御" },
      { type: "dodge", label: "闪避" },
    ];
    const allowed = new Map(legal.map((item) => [item.type, item]));
    $("#actionPanel").innerHTML = definitions.map((definition) => {
      const item = allowed.get(definition.type);
      return `<button class="button ${definition.type === "uppercut" ? "danger" : definition.type === "guard" ? "secondary" : "primary"}" data-action="${definition.type}" ${!item || actionBusy || game.result ? "disabled" : ""}>${definition.label}</button>`;
    }).join("");
    definitions.forEach((definition) => {
      const button = $(`#actionPanel [data-action="${definition.type}"]`);
      const item = allowed.get(definition.type);
      if (button && item) button.onclick = () => gameAction(item);
    });
    if (!legal.length && !game.result) {
      const remaining = me?.current_action?.remaining_seconds;
      $("#actionError").textContent = remaining != null
        ? `动作进行中，约 ${remaining.toFixed(1)} 秒后可再次行动`
        : "等待动作结束";
    } else if (!actionBusy) {
      $("#actionError").textContent = actionErrorMessage;
    }
    return;
  }
  if (!legal.length) {
    $("#actionPanel").innerHTML = `<p>${game.result ? "比赛已经结束" : "等待其他玩家行动"}</p>`;
    return;
  }
  $("#actionPanel").innerHTML = legal.map((item, index) =>
    `<button class="button ${item.type === "declare_bankruptcy" ? "danger" : index === 0 ? "primary" : "ghost"}" data-index="${index}" ${actionBusy ? "disabled" : ""}>${escapeHtml(actionLabel(item, game))}</button>`
  ).join("");
  $("#actionPanel").querySelectorAll("[data-index]").forEach((button) => {
    button.onclick = () => gameAction(legal[Number(button.dataset.index)]);
  });
  $("#actionError").textContent = actionErrorMessage;
}

function renderEvents(game) {
  const events = game?.recent_events || [];
  $("#eventLog").innerHTML = events.slice().reverse().map((event) =>
    `<div class="event-line"><span>#${event.seq}</span><div>${escapeHtml(event.message)}</div></div>`
  ).join("") || "<p>等待第一个动作</p>";
}

function renderGame() {
  const game = room.game;
  $("#gameName").textContent = room.game_meta.name;
  $("#gameClock").textContent = formatTime(game.seconds_remaining);
  $("#gameStatus").textContent = game.result ? "比赛结束" : "比赛进行中";
  if (room.game_id === "boxing") renderBoxing(game);
  else renderMonopoly(game);
  renderActions(game);
  renderEvents(game);
}

function render() {
  if (!room) {
    showView("entry");
    return;
  }
  $("#roomMeta").classList.remove("hidden");
  $("#roomMeta").innerHTML = `<span>${escapeHtml(room.game_meta.name)}</span><span>房间 ${room.room_id}</span><span>${room.players.filter((player) => player.connected).length}/${room.capacity} 在线</span>`;
  if (room.state === "LOBBY" || room.state === "STARTING") {
    showView("lobby");
    renderLobby();
  } else {
    showView("game");
    renderGame();
  }
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

$$(".game-option").forEach((button) => {
  button.onclick = () => selectGame(button.dataset.game);
});
$("#entryForm").onsubmit = createRoom;
$("#joinButton").onclick = joinRoom;
$("#readyButton").onclick = toggleReady;
$("#startButton").onclick = startGame;
$("#leaveButton").onclick = leaveRoom;
$("#gameLeaveButton").onclick = leaveRoom;
$("#homeButton").onclick = () => {
  if (room) leaveRoom();
};
$("#copyRoom").onclick = async () => {
  await navigator.clipboard.writeText(room.room_id);
  $("#lobbyStatus").textContent = "房间码已复制";
};

loadCatalog().catch((error) => {
  $("#entryError").textContent = `平台启动失败：${error.message}`;
});
