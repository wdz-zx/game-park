const $ = (selector) => document.querySelector(selector);
const views = {
  entry: $("#entryView"),
  lobby: $("#lobbyView"),
  game: $("#gameView"),
};

const colors = {
  brown: "#8b5a3c",
  lightblue: "#75b7d1",
  pink: "#d66b9a",
  orange: "#df843d",
  red: "#ce4d45",
  yellow: "#d9b536",
  green: "#3b8c65",
  blue: "#3974a7",
};
const playerColors = ["#d84a3a", "#278b68", "#e0a92b", "#3278a8", "#c85f83", "#d87735"];
const phaseLabels = {
  ROLL: "行动",
  PURCHASE: "购买",
  AUCTION: "拍卖",
  DEBT: "资产处置",
  FINISHED: "结束",
};
const modeLabels = {
  classic: "经典",
  quick: "快速",
  classroom: "3 分钟",
};
const mapLabels = {
  classic: "经典城市",
  classroom: "课堂环线",
};
const resultReasonLabels = {
  last_player: "其他玩家全部破产",
  time_limit: "达到时间上限",
  round_limit: "达到轮次上限",
  stalled: "连续多轮没有有效资产变化",
};

let room = null;
let identity = JSON.parse(localStorage.getItem("monopoly-v2-identity") || "null");
let socket = null;
let selectedMode = "classic";
let selectedMap = "classic";
let toastTimer = null;
let timeoutRefreshVersion = null;
let lastRenderKey = null;
let lastGameEventSeq = null;
let animationEpoch = 0;

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "请求失败");
  return data;
}

function showView(name) {
  Object.entries(views).forEach(([key, element]) => element.classList.toggle("hidden", key !== name));
}

function icon(name) {
  return `<svg aria-hidden="true"><use href="/assets/icons.svg#${name}"></use></svg>`;
}

function toast(message) {
  const element = $("#toast");
  element.textContent = message;
  element.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => element.classList.add("hidden"), 1800);
}

function saveIdentity(result) {
  identity = {
    roomId: result.room_id,
    playerId: result.player_id,
    token: result.session_token,
  };
  localStorage.setItem("monopoly-v2-identity", JSON.stringify(identity));
}

function clearIdentity() {
  identity = null;
  room = null;
  lastRenderKey = null;
  lastGameEventSeq = null;
  animationEpoch += 1;
  localStorage.removeItem("monopoly-v2-identity");
  if (socket) socket.close();
  socket = null;
}

function connectSocket() {
  if (!identity) return;
  if (socket) {
    socket.onclose = null;
    socket.close();
  }
  const protocol = location.protocol === "https:" ? "wss" : "ws";
  socket = new WebSocket(`${protocol}://${location.host}/ws/rooms/${identity.roomId}`);
  socket.onmessage = (event) => {
    room = JSON.parse(event.data);
    render();
  };
  socket.onclose = () => {
    if (identity) setTimeout(connectSocket, 1400);
  };
}

async function createRoom(event) {
  event.preventDefault();
  $("#entryError").textContent = "";
  try {
    const result = await api("/api/rooms", {
      method: "POST",
      body: JSON.stringify({
        name: $("#playerName").value.trim() || "玩家",
        kind: "human",
        mode: selectedMode,
        map_id: selectedMap,
      }),
    });
    saveIdentity(result);
    room = result.room;
    connectSocket();
    render();
  } catch (error) {
    $("#entryError").textContent = error.message;
  }
}

async function joinRoom() {
  $("#entryError").textContent = "";
  const code = $("#joinCode").value.trim().toUpperCase();
  if (code.length !== 6) {
    $("#entryError").textContent = "请输入 6 位房间码";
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
    room = result.room;
    connectSocket();
    render();
  } catch (error) {
    $("#entryError").textContent = error.message;
  }
}

function myRoomPlayer() {
  return room?.players.find((player) => player.id === identity?.playerId);
}

function myGamePlayer() {
  return room?.game?.players.find((player) => player.id === identity?.playerId);
}

async function postAuth(path, extra = {}) {
  try {
    room = await api(path, {
      method: "POST",
      body: JSON.stringify({
        player_id: identity.playerId,
        session_token: identity.token,
        expected_version: room.version,
        ...extra,
      }),
    });
    render();
    if (room.action_feedback?.summary) toast(room.action_feedback.summary);
    return room;
  } catch (error) {
    toast(error.message);
    refreshRoom();
    return null;
  }
}

async function refreshRoom() {
  if (!identity) return false;
  try {
    room = await api(`/api/rooms/${identity.roomId}`);
    render();
    return true;
  } catch {
    clearIdentity();
    showView("entry");
    return false;
  }
}

async function toggleReady() {
  const me = myRoomPlayer();
  await postAuth(`/api/rooms/${room.room_id}/ready`, { ready: !me.ready });
}

async function startGame() {
  await postAuth(`/api/rooms/${room.room_id}/start`);
}

async function configureRoom(settings) {
  const result = await postAuth(`/api/rooms/${room.room_id}/configure`, settings);
  if (result) toast("房间设置已更新，请所有玩家重新准备");
}

async function leaveRoom() {
  try {
    await api(`/api/rooms/${room.room_id}/leave`, {
      method: "POST",
      body: JSON.stringify({
        player_id: identity.playerId,
        session_token: identity.token,
      }),
    });
  } catch {}
  clearIdentity();
  showView("entry");
}

async function gameAction(action, payload = {}) {
  await postAuth(`/api/rooms/${room.room_id}/action`, {
    action,
    payload,
    request_id: `${identity.playerId}-${Date.now()}`,
  });
}

function render() {
  if (!room) {
    lastRenderKey = null;
    showView("entry");
    return;
  }
  const renderKey = `${room.room_id}:${room.version}`;
  if (renderKey === lastRenderKey) return;
  lastRenderKey = renderKey;
  $("#roomMeta").classList.remove("hidden");
  $("#roomMeta").innerHTML = `<span>房间 ${room.room_id}</span><span>${mapLabels[room.map_id] || room.map_id}</span><span>${room.players.filter((p) => p.connected).length}/6 在线</span>`;
  if (room.state === "LOBBY" || room.state === "STARTING") {
    showView("lobby");
    renderLobby();
  } else {
    showView("game");
    renderGame();
  }
}

function avatarSvg(avatar) {
  return `<svg aria-hidden="true"><use href="/assets/avatars.svg#${avatar}"></use></svg>`;
}

function renderLobby() {
  lastGameEventSeq = null;
  animationEpoch += 1;
  views.game.classList.remove("animating");
  $("#roomCode").textContent = room.room_id;
  const playersBySeat = new Map(room.players.map((player) => [player.seat, player]));
  $("#seatGrid").innerHTML = Array.from({ length: 6 }, (_, seat) => {
    const player = playersBySeat.get(seat);
    if (!player) {
      return `<article class="seat"><div class="seat-avatar"><div class="empty-seat">+</div></div><div class="seat-info"><div class="seat-name"><strong>空座位</strong><small>等待加入</small></div><span class="status-pill">OPEN</span></div></article>`;
    }
    return `<article class="seat occupied ${player.ready ? "ready" : ""}">
      ${player.is_host ? '<span class="host-badge">房主</span>' : ""}
      <span class="kind-badge">${player.kind === "agent" ? "AGENT" : "PLAYER"}</span>
      <div class="seat-avatar">${avatarSvg(player.avatar)}</div>
      <div class="seat-info">
        <div class="seat-name"><strong>${escapeHtml(player.name)}</strong><small>${player.connected ? "在线" : "重连中"}</small></div>
        <span class="status-pill">${player.ready ? "READY" : "WAIT"}</span>
      </div>
    </article>`;
  }).join("");
  const me = myRoomPlayer();
  const connected = room.players.filter((player) => player.connected);
  $("#lobbyMapSegment").querySelectorAll("[data-map]").forEach((button) => {
    button.classList.toggle("active", button.dataset.map === room.map_id);
    button.disabled = !me?.is_host;
  });
  $("#lobbyModeSegment").querySelectorAll("[data-mode]").forEach((button) => {
    button.classList.toggle("active", button.dataset.mode === room.mode);
    button.disabled = !me?.is_host;
  });
  $("#settingsStatus").textContent = me?.is_host
    ? "房主可切换地图和规则；修改后所有人需要重新准备。"
    : `等待房主确认 ${mapLabels[room.map_id]} · ${modeLabels[room.mode]}。`;
  $("#readyButton").innerHTML = `${icon("check")}${me?.ready ? "取消准备" : "准备"}`;
  $("#startButton").classList.toggle("hidden", !me?.is_host);
  $("#startButton").disabled = !room.can_start;
  $("#lobbyStatus").textContent = connected.length < 2
    ? "等待至少一名玩家或 Agent 加入"
    : room.can_start
      ? "所有选手已准备，可以开始"
      : `${connected.filter((player) => player.ready).length}/${connected.length} 已准备`;
}

function boardPosition(index, boardLength) {
  const side = boardLength / 4;
  const gridSize = side + 1;
  if (index === 0) return [gridSize, gridSize];
  if (index < side) return [gridSize, gridSize - index];
  if (index === side) return [gridSize, 1];
  if (index < side * 2) return [gridSize - (index - side), 1];
  if (index === side * 2) return [1, 1];
  if (index < side * 3) return [1, index - side * 2 + 1];
  if (index === side * 3) return [1, gridSize];
  return [index - side * 3 + 1, gridSize];
}

function tokenTransform(board, token, index, seat) {
  const cell = board.querySelector(`[data-space-index="${index}"]`);
  if (!cell) return "translate3d(0, 0, 0)";
  const offsets = [
    [-0.24, -0.22],
    [0.24, 0.22],
    [0.24, -0.22],
    [-0.24, 0.22],
    [0, -0.3],
    [0, 0.3],
  ];
  const [offsetX, offsetY] = offsets[seat % offsets.length];
  const tokenSize = token.offsetWidth || 26;
  const x = cell.offsetLeft + cell.offsetWidth * (0.5 + offsetX) - tokenSize / 2;
  const y = cell.offsetTop + cell.offsetHeight * (0.5 + offsetY) - tokenSize / 2;
  return `translate3d(${x}px, ${y}px, 0)`;
}

function setTokenPosition(board, token, index, seat) {
  token.style.transform = tokenTransform(board, token, index, seat);
}

function renderBoardTokens(game, transitionEvents) {
  const board = $("#board");
  const layer = document.createElement("div");
  layer.className = "token-layer";
  board.appendChild(layer);
  const firstPositions = new Map();
  transitionEvents.forEach((event) => {
    if (event.type === "move" && !firstPositions.has(event.player_id)) {
      firstPositions.set(event.player_id, event.from_pos);
    }
  });
  game.players.filter((player) => !player.bankrupt).forEach((player) => {
    const token = document.createElement("div");
    token.className = "board-token";
    token.dataset.playerId = player.id;
    token.title = player.name;
    token.style.setProperty("--token-color", playerColors[player.seat % playerColors.length]);
    token.innerHTML = avatarSvg(player.avatar);
    layer.appendChild(token);
    setTokenPosition(
      board,
      token,
      firstPositions.has(player.id) ? firstPositions.get(player.id) : player.pos,
      player.seat,
    );
  });
}

function finishTokenPositions(game) {
  const board = $("#board");
  game.players.filter((player) => !player.bankrupt).forEach((player) => {
    const token = board.querySelector(`.board-token[data-player-id="${player.id}"]`);
    if (token) setTokenPosition(board, token, player.pos, player.seat);
  });
}

function animationDelay(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds));
}

async function animateDice(event, epoch) {
  const finalDice = event.dice || room?.game?.last_roll || [];
  if (!finalDice[0]) return;
  const dice = [$("#dieOne"), $("#dieTwo")];
  dice.forEach((die) => die.classList.add("rolling"));
  for (let frame = 0; frame < 7; frame += 1) {
    if (epoch !== animationEpoch) return;
    dice[0].textContent = Math.floor(Math.random() * 6) + 1;
    dice[1].textContent = Math.floor(Math.random() * 6) + 1;
    await animationDelay(55 + frame * 8);
  }
  dice[0].textContent = finalDice[0];
  dice[1].textContent = finalDice[1];
  $("#diceTotal").textContent = `合计 ${finalDice[0] + finalDice[1]}`;
  dice.forEach((die) => die.classList.remove("rolling"));
}

async function animateTokenTransform(token, from, to, duration) {
  if (!token.animate) {
    token.style.transform = to;
    await animationDelay(duration);
    return;
  }
  const animation = token.animate(
    [{ transform: from }, { transform: to }],
    { duration, easing: "cubic-bezier(.2,.8,.25,1)", fill: "forwards" },
  );
  await animation.finished.catch(() => {});
  token.style.transform = to;
  animation.cancel();
}

async function animateMove(game, event, epoch) {
  const board = $("#board");
  const player = game.players.find((item) => item.id === event.player_id);
  const token = board.querySelector(`.board-token[data-player-id="${event.player_id}"]`);
  if (!player || !token) return;
  const from = Number(event.from_pos);
  const to = Number(event.to_pos);
  let currentTransform = tokenTransform(board, token, from, player.seat);
  token.style.transform = currentTransform;
  token.classList.add("moving");

  if (event.direct) {
    const target = tokenTransform(board, token, to, player.seat);
    await animateTokenTransform(
      token,
      `${currentTransform} scale(1)`,
      `${target} scale(1.08)`,
      460,
    );
    token.style.transform = target;
  } else {
    const steps = Math.max(0, Number(event.steps) || ((to - from + game.board.length) % game.board.length));
    const duration = game.map_id === "classroom" ? 145 : 95;
    for (let step = 1; step <= steps; step += 1) {
      if (epoch !== animationEpoch) return;
      const position = (from + step) % game.board.length;
      const target = tokenTransform(board, token, position, player.seat);
      await animateTokenTransform(token, currentTransform, target, duration);
      currentTransform = target;
    }
  }
  token.classList.remove("moving");
  setTokenPosition(board, token, to, player.seat);
}

async function playBoardTransitions(game, events, epoch) {
  const visualEvents = events.filter((event) => event.type === "roll" || event.type === "move");
  if (!visualEvents.length || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    finishTokenPositions(game);
    return;
  }
  views.game.classList.add("animating");
  try {
    for (const event of visualEvents) {
      if (epoch !== animationEpoch) return;
      if (event.type === "roll") await animateDice(event, epoch);
      if (event.type === "move") await animateMove(game, event, epoch);
    }
  } finally {
    if (epoch === animationEpoch) {
      finishTokenPositions(game);
      views.game.classList.remove("animating");
    }
  }
}

function renderGame() {
  const game = room.game;
  const isFirstGameFrame = lastGameEventSeq === null || game.event_seq < lastGameEventSeq;
  const transitionEvents = isFirstGameFrame
    ? []
    : game.recent_events.filter((event) => event.seq > lastGameEventSeq);
  lastGameEventSeq = game.event_seq;
  const currentAnimationEpoch = ++animationEpoch;
  const current = game.players.find((player) => player.id === game.current_player_id);
  $("#roundValue").textContent = `${game.round}/${game.max_rounds}`;
  $("#currentValue").textContent = current?.name || "-";
  $("#phaseValue").textContent = phaseLabels[game.phase] || game.phase;
  $("#modeValue").textContent = modeLabels[game.mode] || game.mode;
  $("#mapValue").textContent = mapLabels[game.map_id] || game.map_name;
  $("#turnBanner").textContent = game.result ? "比赛结束" : `${current?.name || ""} 的回合`;
  $("#dieOne").textContent = game.last_roll[0] || "-";
  $("#dieTwo").textContent = game.last_roll[1] || "-";
  $("#diceTotal").textContent = game.last_roll[0] ? `合计 ${game.last_roll[0] + game.last_roll[1]}` : "等待掷骰";

  const center = $(".board-center");
  const board = $("#board");
  const side = game.board.length / 4;
  const gridSize = side + 1;
  board.innerHTML = "";
  board.classList.toggle("compact", game.map_id === "classroom");
  board.style.setProperty("--board-size", gridSize);
  board.appendChild(center);
  game.board.forEach((space, index) => {
    const [row, column] = boardPosition(index, game.board.length);
    const cell = document.createElement("article");
    const isCorner = [0, side, side * 2, side * 3].includes(index);
    const isSpecial = !["property", "railroad", "utility"].includes(space.type);
    cell.className = `space ${isCorner ? "corner" : ""} ${isSpecial ? "special" : ""}`;
    cell.dataset.spaceIndex = index;
    cell.style.gridRow = row;
    cell.style.gridColumn = column;
    if (space.color) cell.style.setProperty("--space-color", colors[space.color]);
    const owner = game.players.find((player) => player.id === space.owner_id);
    if (owner) cell.style.setProperty("--owner-color", playerColors[owner.seat % playerColors.length]);
    cell.innerHTML = `
      ${space.color ? '<span class="color-bar"></span>' : ""}
      ${space.houses ? `<span class="house-row">${space.houses === 5 ? "H" : "■".repeat(space.houses)}</span>` : ""}
      <span class="space-name">${escapeHtml(space.name)}</span>
      ${space.price ? `<span class="space-price">$${space.price}</span>` : ""}
      ${owner ? '<span class="owner-mark"></span>' : ""}
      ${space.monopoly ? '<span class="monopoly-mark">×2</span>' : ""}`;
    board.appendChild(cell);
  });
  renderBoardTokens(game, transitionEvents);
  renderContext(game, current);
  renderActions(game);
  renderEvents(game);
  renderPlayers(game);
  updateGameClock();
  if (game.result) renderResult(game.result);
  requestAnimationFrame(() => {
    playBoardTransitions(game, transitionEvents, currentAnimationEpoch);
  });
}

function secondsRemaining(game) {
  return Math.max(0, Math.ceil(game.max_seconds - (Date.now() / 1000 - game.started_at)));
}

function formatClock(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

function updateGameClock() {
  const game = room?.game;
  if (!game || !$("#gameView") || views.game.classList.contains("hidden")) return;
  const remaining = game.result ? 0 : secondsRemaining(game);
  $("#timeValue").textContent = `${formatClock(remaining)} · ${game.remaining_rounds}轮`;
  if (!remaining && room.state === "PLAYING" && timeoutRefreshVersion !== room.version) {
    timeoutRefreshVersion = room.version;
    refreshRoom();
  }
}

function renderContext(game, current) {
  const panel = $("#contextPanel");
  if (game.phase === "PURCHASE") {
    const property = game.board.find((space) => space.id === game.pending.property_id);
    panel.innerHTML = `<strong>${escapeHtml(property.name)}</strong>售价 $${property.price}，基础租金 $${property.base_rent}`;
  } else if (game.phase === "AUCTION") {
    const property = game.board.find((space) => space.id === game.pending.property_id);
    const bidder = game.players.find((player) => player.id === game.pending.bidder_id);
    panel.innerHTML = `<strong>${escapeHtml(property.name)} 拍卖中</strong>当前 $${game.pending.current_bid}，等待 ${escapeHtml(bidder?.name || "")} 出价`;
  } else if (game.phase === "DEBT") {
    panel.innerHTML = `<strong>${escapeHtml(current?.name || "")} 现金不足</strong>出售建筑或抵押地产，仍无法清偿时再宣告破产`;
  } else {
    const position = game.board[current?.pos || 0];
    panel.innerHTML = `<strong>${escapeHtml(position?.name || "等待")}</strong>${current ? `现金 $${current.money} · 净资产 $${current.net_worth}` : ""}`;
  }
}

function renderActions(game) {
  const panel = $("#actionPanel");
  const me = myGamePlayer();
  const actions = me?.legal_actions || [];
  if (!actions.length) {
    panel.innerHTML = `<span class="lobby-status">${game.result ? "比赛已经结束" : "等待其他玩家行动"}</span>`;
    return;
  }
  const primary = actions.filter((item) => ["roll", "buy", "pass", "pay_bail", "use_jail_card", "auction_pass", "declare_bankruptcy"].includes(item.type));
  const bid = actions.find((item) => item.type === "auction_bid");
  const management = actions.filter((item) => ["build", "sell_house", "mortgage", "unmortgage"].includes(item.type));
  const labels = {
    roll: "掷骰子", buy: "购买", pass: "进入拍卖", pay_bail: "支付保释金",
    use_jail_card: "使用出狱卡", auction_pass: "退出拍卖", declare_bankruptcy: "宣告破产",
  };
  panel.innerHTML = primary.map((item) => {
    const iconName = item.type === "roll" ? "dice" : item.type === "buy" ? "wallet" : item.type.includes("auction") || item.type === "pass" ? "gavel" : "check";
    return `<button class="button ${item.type === "roll" || item.type === "buy" ? "primary" : "secondary"}" data-action="${item.type}">${icon(iconName)}${labels[item.type]}</button>`;
  }).join("");
  if (bid) {
    panel.insertAdjacentHTML("beforeend", `<input id="bidAmount" type="number" min="${bid.minimum}" value="${bid.minimum}"><button class="button primary" id="bidButton">${icon("gavel")}出价</button>`);
  }
  if (management.length) {
    const options = management.map((item, index) => {
      const property = game.board.find((space) => space.id === item.property_id);
      const label = { build: "建房", sell_house: "卖房", mortgage: "抵押", unmortgage: "赎回" }[item.type];
      return `<option value="${index}">${label} · ${escapeHtml(property.name)} · $${item.amount}</option>`;
    }).join("");
    panel.insertAdjacentHTML("beforeend", `<select id="managementSelect">${options}</select><button class="button ghost" id="managementButton">${icon("building")}执行</button>`);
    $("#managementButton").onclick = () => {
      const item = management[Number($("#managementSelect").value)];
      gameAction(item.type, { property_id: item.property_id });
    };
  }
  panel.querySelectorAll("[data-action]").forEach((button) => {
    button.onclick = () => gameAction(button.dataset.action);
  });
  if (bid) $("#bidButton").onclick = () => gameAction("auction_bid", { amount: Number($("#bidAmount").value) });
}

function renderEvents(game) {
  $("#eventLog").innerHTML = game.recent_events.slice().reverse().map((event) =>
    `<div class="event-line"><span>R${event.round}</span><div>${escapeHtml(event.message)}</div></div>`
  ).join("");
}

function renderPlayers(game) {
  const groupIds = Object.keys(game.color_groups || {});
  $("#playerRail").innerHTML = game.players.map((player) => {
    const ownedGroups = groupIds.map((group) => {
      const properties = game.board.filter((space) => space.color === group);
      const count = properties.filter((space) => space.owner_id === player.id).length;
      return `<i class="group-dot ${count === properties.length ? "owned" : ""}" style="--dot-color:${colors[group]}" title="${count}/${properties.length}"></i>`;
    }).join("");
    return `<article class="player-card ${player.id === game.current_player_id ? "active" : ""}">
      <div class="player-head">
        ${avatarSvg(player.avatar)}
        <div><strong>${escapeHtml(player.name)}</strong><small>${player.kind === "agent" ? "Agent" : "玩家"} · ${player.bankrupt ? "已破产" : `位置 ${player.pos}`}</small></div>
        <span class="money">$${player.money}</span>
      </div>
      <div class="player-stats"><span>净资产 $${player.net_worth}</span><span>地产 ${player.properties.length}</span></div>
      <div class="group-progress">${ownedGroups}</div>
    </article>`;
  }).join("");
}

function renderResult(result) {
  const winner = result.rankings[0];
  $("#resultTitle").textContent = `${winner.name} 获胜`;
  $("#rankings").innerHTML = result.rankings.map((item, index) =>
    `<div class="rank-row"><strong>#${index + 1}</strong><span>${escapeHtml(item.name)}${item.bankrupt ? " · 破产" : ""}</span><strong>$${item.net_worth}</strong></div>`
  ).join("");
  $("#resultReason").textContent = resultReasonLabels[result.reason] || result.reason;
  $("#resultModal").classList.remove("hidden");
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;",
  })[character]);
}

$("#entryForm").addEventListener("submit", createRoom);
$("#joinButton").addEventListener("click", joinRoom);
$("#readyButton").addEventListener("click", toggleReady);
$("#startButton").addEventListener("click", startGame);
$("#leaveButton").addEventListener("click", leaveRoom);
$("#copyRoom").addEventListener("click", async () => {
  await navigator.clipboard.writeText(room.room_id);
  toast("房间码已复制");
});
$("#backToEntry").addEventListener("click", async () => {
  $("#resultModal").classList.add("hidden");
  await leaveRoom();
});
$("#modeSegment").addEventListener("click", (event) => {
  const button = event.target.closest("[data-mode]");
  if (!button) return;
  selectedMode = button.dataset.mode;
  $("#modeSegment").querySelectorAll("button").forEach((item) => item.classList.toggle("active", item === button));
});
$("#mapSegment").addEventListener("click", (event) => {
  const button = event.target.closest("[data-map]");
  if (!button) return;
  selectedMap = button.dataset.map;
  $("#mapSegment").querySelectorAll("button").forEach((item) => item.classList.toggle("active", item === button));
});
$("#lobbyMapSegment").addEventListener("click", (event) => {
  const button = event.target.closest("[data-map]");
  if (!button || button.disabled || button.dataset.map === room.map_id) return;
  configureRoom({ map_id: button.dataset.map });
});
$("#lobbyModeSegment").addEventListener("click", (event) => {
  const button = event.target.closest("[data-mode]");
  if (!button || button.disabled || button.dataset.mode === room.mode) return;
  configureRoom({ mode: button.dataset.mode });
});

setInterval(updateGameClock, 1000);

if (identity) {
  refreshRoom().then((restored) => {
    if (restored) connectSocket();
  });
} else {
  showView("entry");
}
