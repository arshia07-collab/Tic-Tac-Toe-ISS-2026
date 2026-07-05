/**
 * websocket.js
 * ------------
 * Shared helper: builds the correct ws:// or wss:// URL
 * and exposes a simple createWS(path, onMessage) function.
 *
 * Included by both lobby.html and game.html via <script> tag.
 */

function createWS(path, onMessage) {
  /**
   * path      — e.g. "/ws/lobby/CS21B001"  or  "/ws/game/a3f9c2b1/CS21B001"
   * onMessage — function(data) called with parsed JSON on every message
   *
   * Returns the WebSocket object so callers can .send() on it.
   */
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const url   = `${proto}://${location.host}${path}`;
  const ws    = new WebSocket(url);

  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      onMessage(data);
    } catch (e) {
      console.error("WS parse error", e);
    }
  };

  ws.onerror = (e) => console.error("WebSocket error", e);

  return ws;
}