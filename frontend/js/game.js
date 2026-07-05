/**
 * game.js — updated for new layout
 * Players flank the board; active player side pulses
 */

const params  = new URLSearchParams(location.search);
const roomId  = params.get("room");
const playerX = params.get("x");
const playerO = params.get("o");

let myUid     = null;
let ws        = null;
let gameOver  = false;
let prevBoard = Array(9).fill(null);

const WIN_LINES = [
  [0,1,2],[3,4,5],[6,7,8],
  [0,3,6],[1,4,7],[2,5,8],
  [0,4,8],[2,4,6],
];

async function init() {
  const res = await fetch("/me", { credentials: "include" });
  if (!res.ok) { window.location.href = "/"; return; }

  const data = await res.json();
  myUid = data.uid;

  document.getElementById("label-x").textContent = playerX;
  document.getElementById("label-o").textContent = playerO;

  if (playerX === myUid) document.getElementById("you-x").classList.remove("hidden");
  if (playerO === myUid) document.getElementById("you-o").classList.remove("hidden");

  renderBoard([null,null,null,null,null,null,null,null,null], null, true);

  ws = createWS(`/ws/game/${roomId}/${myUid}`, handleMessage);
}

function handleMessage(msg) {
  if (msg.type === "game_update") {
    const newBoard = msg.board;
    const newIdx = newBoard.findIndex((cell, i) => cell && !prevBoard[i]);
    prevBoard = [...newBoard];

    updateTurnBar(msg.turn, msg.status);
    updatePlayerSides(msg.turn, msg.status);
    renderBoard(newBoard, newIdx, msg.status !== "ongoing");
    updateStatus(msg.status, newBoard);
  }
}

function renderBoard(board, newIdx, locked) {
  const boardEl = document.getElementById("board");
  boardEl.innerHTML = board.map((cell, i) => {
    const mark    = cell || "";
    const isNew   = i === newIdx;
    const classes = ["cell", cell ? "filled" : "", locked ? "locked" : "", mark]
      .filter(Boolean).join(" ");

    return `<div class="${classes}" data-index="${i}">
      ${mark ? `<span class="cell-mark${isNew ? " animate" : ""}">${mark}</span>` : ""}
    </div>`;
  }).join("");

  boardEl.querySelectorAll(".cell").forEach((cell) => {
    cell.addEventListener("click", () => sendMove(parseInt(cell.dataset.index)));
  });
}

function highlightWinningLine(board) {
  for (const line of WIN_LINES) {
    const [a, b, c] = line;
    if (board[a] && board[a] === board[b] && board[a] === board[c]) {
      const cells = document.getElementById("board").querySelectorAll(".cell");
      line.forEach((idx) => cells[idx].classList.add("win-cell"));
      return true;
    }
  }
  return false;
}

function updatePlayerSides(currentTurnUid, status) {
  const sideX = document.getElementById("side-x");
  const sideO = document.getElementById("side-o");
  sideX.classList.remove("active");
  sideO.classList.remove("active");
  if (status === "ongoing") {
    if (currentTurnUid === playerX) sideX.classList.add("active");
    else sideO.classList.add("active");
  }
}

function updateTurnBar(currentTurnUid, status) {
  const bar = document.getElementById("turn-bar");
  if (status !== "ongoing") {
    bar.textContent = "game over";
    bar.className   = "turn-bar";
    return;
  }
  const isMyTurn  = currentTurnUid === myUid;
  bar.textContent = isMyTurn ? "▶ YOUR TURN" : `waiting for ${currentTurnUid}...`;
  bar.className   = "turn-bar" + (isMyTurn ? " my-turn" : " opp-turn");
}

function updateStatus(status, board) {
  const el      = document.getElementById("game-status");
  const backBtn = document.getElementById("btn-back");

  if (status === "ongoing") {
    el.textContent = "";
    el.className   = "game-status";
    return;
  }

  gameOver = true;
  backBtn.classList.remove("hidden");

  const hadWinner = highlightWinningLine(board);
  if (hadWinner) {
    setTimeout(() => {
      const boardEl = document.getElementById("board");
      boardEl.classList.add("shake");
      boardEl.addEventListener("animationend", () => boardEl.classList.remove("shake"), { once: true });
    }, 180);
  }

  if (status === "draw") {
    el.textContent = "it's a draw!";
    el.className   = "game-status draw";
  } else if (status.startsWith("win:")) {
    const winner = status.split(":")[1];
    const iWon   = winner === myUid;
    el.textContent = iWon ? "🏆 you win!" : `${winner} wins`;
    el.className   = "game-status " + (iWon ? "win" : "lose");
  } else if (status.startsWith("forfeit:")) {
    const winner = status.split(":")[1];
    const iWon   = winner === myUid;
    el.textContent = iWon
      ? "🏆 opponent disconnected — you win!"
      : "you disconnected — forfeit loss";
    el.className   = "game-status " + (iWon ? "win" : "lose");
  }
}

function sendMove(cellIndex) {
  if (gameOver) return;
  if (!ws || ws.readyState !== WebSocket.OPEN) return;
  ws.send(JSON.stringify({ type: "move", cell: cellIndex }));
}

document.getElementById("btn-back").addEventListener("click", () => {
  window.location.href = "/lobby";
});

init();