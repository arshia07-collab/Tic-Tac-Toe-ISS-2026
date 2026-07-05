/**
 * lobby.js — vertical player list + slide-in challenge panel
 */

let myUid             = null;
let myName            = null;
let ws                = null;
let pendingChallenger = null;  // uid of person who challenged ME (I am the target)
let sentChallengeTo   = null;  // uid of person I challenged (I am the challenger)
let selectedTarget    = null;
let lastUsers         = [];

async function init() {
  const res = await fetch("/me", { credentials: "include" });
  if (!res.ok) { window.location.href = "/"; return; }

  const data = await res.json();
  myUid  = data.uid;
  myName = data.name || data.uid;
  document.getElementById("my-uid").textContent = myName;

  document.getElementById("panel-my-uid").textContent    = myName;
  document.getElementById("panel-my-avatar").textContent = (myName).slice(0,1).toUpperCase();

  wirePanelClose();
  connectLobbyWS();
}

function connectLobbyWS() {
  ws = createWS(`/ws/lobby/${myUid}`, handleMessage);
  ws.onclose = () => {
    showToast("Disconnected — reconnecting...");
    setTimeout(connectLobbyWS, 2000);
  };
}

function handleMessage(msg) {
  switch (msg.type) {
    case "lobby_update":
      lastUsers = msg.users_detailed || msg.users;
      renderList(lastUsers);
      break;

    case "challenge":
      // Someone challenged ME — store who and show the popup
      pendingChallenger = msg.from_uid;
      document.getElementById("challenge-text").textContent =
        `${msg.from_name} (${msg.from_uid}) wants to play!`;
      showIncomingChallengePopup();
      break;

    case "challenge_accepted":
      // Both players receive this. sentChallengeTo tells us our role:
      //   set     → I sent the challenge → show accepted popup, then redirect
      //   null    → I received the challenge → redirect immediately
      if (sentChallengeTo) {
        sentChallengeTo = null;
        showAcceptedPopup(msg);
      } else {
        window.location.href = `/game?room=${msg.room_id}&x=${msg.player_x}&o=${msg.player_o}`;
      }
      break;

    case "challenge_declined":
      sentChallengeTo = null;
      showToast(`${msg.by} declined your challenge.`);
      break;

    case "error":
      showToast(msg.message);
      break;
  }
}

/* ── Render vertical player list ────────────────────────────── */
function renderList(users) {
  const list = document.getElementById("player-list");
  if (!users || users.length === 0) {
    list.innerHTML = `<p class="empty-msg">no one else is online</p>`;
    return;
  }

  const sorted = [...users].sort((a, b) => {
    const aUid = typeof a === "string" ? a : a.uid;
    const bUid = typeof b === "string" ? b : b.uid;
    if (aUid === myUid) return -1;
    if (bUid === myUid) return 1;
    return 0;
  });

  list.innerHTML = sorted.map((u, idx) => {
    const uid     = typeof u === "string" ? u : u.uid;
    const name    = typeof u === "object" && u.name ? u.name : uid;
    const elo     = typeof u === "object" && u.elo_rating ? u.elo_rating : null;
    const rank    = typeof u === "object" && u.rank ? u.rank : null;
    const isMe    = uid === myUid;
    const avatarContent = name.slice(0,1).toUpperCase();

    return `
      <div class="player-row ${isMe ? "is-me" : ""}"
           style="animation-delay:${idx * 0.04}s"
           onclick="${isMe ? "" : `openChallengePanel('${uid}')`}">
        <div class="row-avatar">${avatarContent}</div>
        <div class="row-info">
          <div class="row-name">${name}</div>
          <div class="row-uid">${uid}</div>
          <div class="row-meta">
            ${elo  ? `<span class="row-elo">ELO ${elo}</span>` : ""}
            ${rank ? `<span class="row-rank">#${rank}</span>` : ""}
            ${isMe ? `<span class="row-you">— you</span>` : ""}
          </div>
        </div>
        ${!isMe ? `<div class="row-action"><button class="challenge-btn" onclick="event.stopPropagation();openChallengePanel('${uid}')">⚔️ Challenge</button></div>` : ""}
      </div>`;
  }).join("");
}

/* ── Open challenge panel for a target ─────────────────────── */
function openChallengePanel(targetUid) {
  selectedTarget = targetUid;

  const user = lastUsers.find(u => (typeof u === "string" ? u : u.uid) === targetUid);
  const elo   = user && typeof user === "object" ? user.elo_rating : null;
  const rank  = user && typeof user === "object" ? user.rank : null;
  const name  = user && typeof user === "object" && user.name ? user.name : targetUid;
  const rankEmojis = ["🥇","🥈","🥉"];
  const rankLabel  = rank ? (rank <= 3 ? rankEmojis[rank-1] : `#${rank}`) : "";

  document.getElementById("panel-opp-avatar").textContent = name.slice(0,1).toUpperCase();
  document.getElementById("panel-opp-name").textContent   = name;
  document.getElementById("panel-opp-uid").textContent    = targetUid;
  document.getElementById("panel-opp-elo").textContent    = elo ? `ELO ${elo}` : "ELO —";
  document.getElementById("panel-opp-rank").textContent   = rankLabel;

  document.getElementById("panel-empty").classList.add("hidden");
  document.getElementById("panel-body").classList.remove("hidden");
  document.getElementById("side-panel").classList.add("open");
}

/* ── Wire panel close / cancel ──────────────────────────────── */
function wirePanelClose() {
  document.getElementById("panel-close").addEventListener("click", closePanel);
  document.getElementById("panel-cancel-btn").addEventListener("click", closePanel);
  document.getElementById("panel-send-btn").addEventListener("click", () => {
    if (selectedTarget) sendChallenge(selectedTarget);
  });
}

function closePanel() {
  document.getElementById("side-panel").classList.remove("open");
  selectedTarget = null;
  setTimeout(() => {
    document.getElementById("panel-empty").classList.remove("hidden");
    document.getElementById("panel-body").classList.add("hidden");
  }, 350);
}

/* ── Send challenge ─────────────────────────────────────────── */
function sendChallenge(targetUid) {
  sentChallengeTo = targetUid;
  ws.send(JSON.stringify({ type: "challenge", target_uid: targetUid, challenger_name: myName || myUid }));
  showToast(`Challenge sent to ${targetUid}...`);
  closePanel();
}

/* ── Incoming challenge popup (shown to the person being challenged) ── */
function showIncomingChallengePopup() {
  document.getElementById("popup-challenge").classList.remove("hidden");
  document.getElementById("popup-accepted").classList.add("hidden");
  document.getElementById("challenge-overlay").classList.add("visible");
  document.getElementById("left-area").classList.add("blurred");
}

function hideOverlay() {
  document.getElementById("challenge-overlay").classList.remove("visible");
  document.getElementById("left-area").classList.remove("blurred");
}

/* ── Accepted popup (shown to the challenger after opponent accepts) ── */
function showAcceptedPopup(msg) {
  const opponentUid = msg.player_o;
  const user = lastUsers.find(u => (typeof u === "string" ? u : u.uid) === opponentUid);
  const name = user && typeof user === "object" && user.name ? user.name : opponentUid;

  document.getElementById("accepted-text").textContent = `${name} accepted! Starting match...`;
  document.getElementById("popup-challenge").classList.add("hidden");
  document.getElementById("popup-accepted").classList.remove("hidden");
  document.getElementById("challenge-overlay").classList.add("visible");
  document.getElementById("left-area").classList.add("blurred");

  // Redirect after loader bar completes (matches 2s CSS animation)
  setTimeout(() => {
    window.location.href = `/game?room=${msg.room_id}&x=${msg.player_x}&o=${msg.player_o}`;
  }, 2000);
}

/* ── Respond to incoming challenge ──────────────────────────── */
function respondChallenge(accepted) {
  if (!accepted) {
    hideOverlay();
    ws.send(JSON.stringify({ type: "challenge_response", challenger_uid: pendingChallenger, accepted: false }));
    showToast("Challenge declined.");
    pendingChallenger = null;
    return;
  }
  // Send acceptance — server broadcasts challenge_accepted to both sides
  ws.send(JSON.stringify({ type: "challenge_response", challenger_uid: pendingChallenger, accepted: true }));
  pendingChallenger = null;
  hideOverlay();
}

async function logout() {
  await fetch("/logout", { method: "POST", credentials: "include" });
  window.location.href = "/";
}

function showToast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.classList.add("show");
  setTimeout(() => t.classList.remove("show"), 3000);
}

document.getElementById("btn-logout").addEventListener("click", logout);
document.getElementById("btn-accept").addEventListener("click",  () => respondChallenge(true));
document.getElementById("btn-decline").addEventListener("click", () => respondChallenge(false));

init();