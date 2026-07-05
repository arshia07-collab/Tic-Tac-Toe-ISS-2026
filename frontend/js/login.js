document.addEventListener('DOMContentLoaded', () => {

  const video       = document.getElementById('video');
  const canvas      = document.getElementById('canvas');
  const captureBtn  = document.getElementById('captureBtn');
  const statusEl    = document.getElementById('status');
  const statusText  = document.getElementById('statusText');
  const scanOverlay = document.getElementById('scanOverlay');

  // Floating X/O background
  (function spawnFloaters() {
    const container = document.getElementById('floaters');
    const symbols = ['X', 'X', 'O', 'O', 'X', 'O'];

    for (let i = 0; i < 22; i++) {
      const el = document.createElement('div');
      const sym = symbols[Math.floor(Math.random() * symbols.length)];

      el.className = 'floater ' + (sym === 'X' ? 'x' : 'o');
      el.textContent = sym;

      const size = 12 + Math.random() * 28;

      el.style.cssText = `
        left:${Math.random() * 100}%;
        top:${15 + Math.random() * 80}%;
        font-size:${size}px;
        animation-duration:${6 + Math.random() * 10}s;
        animation-delay:${Math.random() * 9}s;
      `;

      container.appendChild(el);
    }
  })();

  captureBtn.addEventListener('click', function () {
    video.classList.add('blurred');
    document.getElementById('scanLine').style.display = 'none';
  }, true);

  function setStatus(type, msg) {
    statusEl.className = 'status ' + type;
    statusText.textContent = msg;
  }

  async function startCamera() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true });
      video.srcObject = stream;

      video.onloadedmetadata = () => {
        setStatus('ready', 'Camera ready — position your face');
        captureBtn.disabled = false;
      };
    } catch (err) {
      setStatus('error', 'Camera access denied');
      console.error(err);
    }
  }

  function captureFrame() {
    canvas.width  = video.videoWidth;
    canvas.height = video.videoHeight;

    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0);

    return canvas.toDataURL('image/jpeg', 0.9);
  }

  captureBtn.addEventListener("click", captureAndLogin);

  async function captureAndLogin() {
    captureBtn.disabled = true;
    scanOverlay.classList.add('active');
    setStatus('loading', 'Scanning...');

    const imageData = captureFrame();

    try {
      const res = await fetch('/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image: imageData }),
        credentials: 'include'
      });

      scanOverlay.classList.remove('active');

      if (res.ok) {
        const data = await res.json();
        setStatus('success', `Welcome ${data.name}`);
        setTimeout(() => window.location.href = '/lobby', 1000);
      } else {
        setStatus('error', 'Recognition failed');
        captureBtn.disabled = false;
      }
    } catch (err) {
      scanOverlay.classList.remove('active');
      setStatus('error', 'Server error');
      captureBtn.disabled = false;
    }
  }

  startCamera();

});