/**
 * leaderboard.js
 */

let selfUid = null;
let refreshTimer = null;

async function init() {
  const meRes = await fetch("/me", { credentials: "include" });
  if (!meRes.ok) { window.location.href = "/"; return; }

  const me = await meRes.json();
  selfUid = me.uid;
  document.getElementById("headerName").textContent = me.name || me.uid;

  await loadLeaderboard();
  refreshTimer = setInterval(loadLeaderboard, 15_000);
}

async function loadLeaderboard() {
  try {
    const res = await fetch("/api/leaderboard", { credentials: "include" });
    if (!res.ok) { window.location.href = "/"; return; }
    const { players } = await res.json();
    renderPodium(players);
    renderTable(players);
  } catch (e) {
    console.error("Leaderboard fetch failed:", e);
  }
}

function renderPodium(players) {
  const slots = [
    { nameId: "p1name", eloId: "p1elo", player: players[0] },
    { nameId: "p2name", eloId: "p2elo", player: players[1] },
    { nameId: "p3name", eloId: "p3elo", player: players[2] },
  ];

  slots.forEach(({ nameId, eloId, player }) => {
    if (!player) return;
    document.getElementById(nameId).textContent = player.name || player.uid;
    document.getElementById(eloId).textContent  = player.elo_rating;
  });
}

function renderTable(players) {
  const tbody = document.getElementById("lbTableBody");

  if (!players.length) {
    tbody.innerHTML = `<tr><td colspan="4" class="lb-loading mono">No players found.</td></tr>`;
    return;
  }

  tbody.innerHTML = players.map((p, i) => {
    const rank     = i + 1;
    const isSelf   = p.uid === selfUid;
    const initial  = (p.name || p.uid).charAt(0).toUpperCase();

    let rankClass = "rank-cell";
    if (rank <= 3) rankClass += ` top3 rank-${rank}`;
    const rankLabel = rank <= 3
      ? ["🥇", "🥈", "🥉"][rank - 1]
      : `#${rank}`;

    const statusBadge = p.is_online
      ? `<span class="status-badge online"><span class="status-dot"></span>ONLINE</span>`
      : `<span class="status-badge offline"><span class="status-dot"></span>OFFLINE</span>`;

    const rowClass = [
      isSelf ? 'is-self' : '',
      rank === 1 ? 'rank-1-row' : '',
      rank === 2 ? 'rank-2-row' : '',
      rank === 3 ? 'rank-3-row' : '',
    ].filter(Boolean).join(' ');

    return `
      <tr class="${rowClass}">
        <td class="${rankClass}">${rankLabel}</td>
        <td>
          <div class="player-cell">
            <div class="player-avatar">${initial}</div>
            <div>
              <div class="player-name">${escHtml(p.name || p.uid)}</div>
              <div class="player-uid">${escHtml(p.uid)}</div>
            </div>
          </div>
        </td>
        <td class="elo-cell ${p.elo_rating >= 1200 ? 'elo-high' : p.elo_rating >= 1000 ? 'elo-mid' : 'elo-normal'}">${p.elo_rating}</td>
        <td class="status-cell">${statusBadge}</td>
      </tr>
    `;
  }).join("");
}

function escHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

document.getElementById("logoutBtn").addEventListener("click", async () => {
  clearInterval(refreshTimer);
  await fetch("/logout", { method: "POST", credentials: "include" });
  window.location.href = "/";
});

init();