// State management
let ws = null;
let reconnectInterval = 3000;

// DOM Elements
const connBadge = document.getElementById('conn-badge');
const connText = document.getElementById('conn-text');
const lockWrapper = document.getElementById('lock-wrapper');
const lockStateLabel = document.getElementById('lock-state-label');
const lastEventTime = document.getElementById('last-event-time');
const lastEventName = document.getElementById('last-event-name');

// Diagnostics
const confidenceVal = document.getElementById('confidence-val');
const confidenceBar = document.getElementById('confidence-bar');
const diagKeyword = document.getElementById('diag-keyword');
const diagReason = document.getElementById('diag-reason');
const diagZcr = document.getElementById('diag-zcr');
const diagSte = document.getElementById('diag-ste');

// Audio Player
const audioPlayer = document.getElementById('audio-player');
const audioFilename = document.getElementById('audio-filename');

// Feedback elements
const feedbackCard = document.getElementById('feedback-card');
const feedbackBadge = document.getElementById('feedback-badge');
const feedbackText = document.getElementById('feedback-text');
const spectralMetrics = document.getElementById('spectral-metrics');
const metricLow = document.getElementById('metric-low');
const metricSpeech = document.getElementById('metric-speech');
const metricHigh = document.getElementById('metric-high');
const metricFlatness = document.getElementById('metric-flatness');
const metricDominance = document.getElementById('metric-dominance');

// Template Matching UI elements
const templateMatchingCard = document.getElementById('template-matching-card');
const matchingScoreBadge = document.getElementById('matching-score-badge');
const syllablesContainer = document.getElementById('syllables-container');
const btnPlayRef = document.getElementById('btn-play-ref');

// Tables and console
const historyBody = document.getElementById('history-body');
const consoleBox = document.getElementById('console-box');

// Canvas context setups
const waveformCanvas = document.getElementById('waveform-canvas');
const waveformCtx = waveformCanvas.getContext('2d');
const fftCanvas = document.getElementById('fft-canvas');
const fftCtx = fftCanvas.getContext('2d');
const spectrogramCanvas = document.getElementById('spectrogram-canvas');
const spectrogramCtx = spectrogramCanvas.getContext('2d');
const chkPitch = document.getElementById('chk-pitch');
const chkEnergy = document.getElementById('chk-energy');

// State for advanced plots
let activeKeyword = "vung_oi_mo_ra_vn";
let currentSpectrogram = null;
let currentPitch = null;
let currentEnergy = null;
let currentWaveform = null;
let currentFFT = null;
let currentArchiveData = [];
let activeLanguageFilter = 'all';

// Initialize canvases
function initCanvases() {
    // Resize canvases to their client rects
    waveformCanvas.width = waveformCanvas.parentElement.clientWidth - 32;
    waveformCanvas.height = 180;
    fftCanvas.width = fftCanvas.parentElement.clientWidth - 32;
    fftCanvas.height = 180;
    spectrogramCanvas.width = spectrogramCanvas.parentElement.clientWidth - 32;
    spectrogramCanvas.height = 180;
    
    // Draw empty canvas states
    drawEmptyCanvas(waveformCtx, waveformCanvas.width, waveformCanvas.height, "Waveform (Time Domain)");
    drawEmptyCanvas(fftCtx, fftCanvas.width, fftCanvas.height, "FFT Frequency Spectrum (Log dB)");
    drawEmptyCanvas(spectrogramCtx, spectrogramCanvas.width, spectrogramCanvas.height, "2D Spectrogram (0 - 5kHz)");
    
    // Redraw all canvases if data is cached
    if (currentWaveform) {
        drawWaveform(currentWaveform);
    }
    if (currentFFT) {
        drawFFT(currentFFT);
    }
    if (currentSpectrogram) {
        drawSpectrogram(currentSpectrogram);
    }
}

let activeArchiveFile = null;

window.addEventListener('resize', initCanvases);
window.addEventListener('load', () => {
    initCanvases();
    connectWebSocket();
    loadArchive();
    
    // Bind refresh button
    document.getElementById('btn-refresh-archive').addEventListener('click', loadArchive);
    
    // Bind language filter buttons
    document.querySelectorAll('.btn-filter').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.btn-filter').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            activeLanguageFilter = btn.getAttribute('data-filter');
            renderArchiveList();
        });
    });
    
    // Bind overlay checkboxes
    chkPitch.addEventListener('change', () => {
        if (currentSpectrogram) drawSpectrogram(currentSpectrogram);
    });
    chkEnergy.addEventListener('change', () => {
        if (currentSpectrogram) drawSpectrogram(currentSpectrogram);
    });
    
    // Bind play reference button
    btnPlayRef.addEventListener('click', () => {
        const refAudio = new Audio();
        const refFilename = activeKeyword.includes("vung_oi_mo_ra_vn") ? "vung_oi_mo_ra_vn.wav" : (activeKeyword.includes("open_sesame_en") ? "open_sesame_en.wav" : "sesam_oeffne_dich_de.wav");
        refAudio.src = `/reference/${refFilename}`;
        refAudio.play().catch(e => console.error("Error playing reference audio:", e));
        appendConsoleLine("System", "Playing reference template: " + refFilename, "system-msg");
    });

    // Bind click event on open mouth to trigger lightbox
    const openMouthGroup = document.getElementById('mo');
    const landmarkSvgImg = document.getElementById('landmark-svg-img');
    const lightboxModal = document.getElementById('lightbox-modal');
    const lightboxImg = document.getElementById('lightbox-img');
    const lightboxCaption = document.getElementById('lightbox-caption');
    const lightboxClose = document.getElementById('lightbox-close');

    function openLightbox() {
        if (openMouthGroup && openMouthGroup.style.display !== 'none') {
            const currentHref = landmarkSvgImg ? landmarkSvgImg.getAttribute('href') : '';
            if (currentHref) {
                lightboxImg.src = currentHref;
                
                // Get appropriate caption based on activeKeyword
                let captionText = "Landmark Detail";
                if (activeKeyword.includes('vn')) {
                    captionText = "Bánh mì Bò kho (Vietnamese Beef Stew)";
                } else if (activeKeyword.includes('en')) {
                    captionText = "Fish and Chips (English Platter)";
                } else if (activeKeyword.includes('de')) {
                    captionText = "Bratwurst & Pretzels (German Platter)";
                }
                lightboxCaption.innerText = captionText;
                
                lightboxModal.style.display = 'flex';
                setTimeout(() => {
                    lightboxModal.classList.add('show');
                }, 10);
            }
        }
    }

    function closeLightbox() {
        if (lightboxModal) {
            lightboxModal.classList.remove('show');
            setTimeout(() => {
                lightboxModal.style.display = 'none';
            }, 300);
        }
    }

    if (openMouthGroup) {
        openMouthGroup.addEventListener('click', openLightbox);
    }
    if (lightboxClose) {
        lightboxClose.addEventListener('click', closeLightbox);
    }
    if (lightboxModal) {
        lightboxModal.addEventListener('click', (e) => {
            if (e.target === lightboxModal) {
                closeLightbox();
            }
        });
    }
});

function drawEmptyCanvas(ctx, w, h, label) {
    ctx.fillStyle = '#0b0f19';
    ctx.fillRect(0, 0, w, h);
    
    // Grid Lines
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.03)';
    ctx.lineWidth = 1;
    for (let x = 0; x < w; x += 40) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, h);
        ctx.stroke();
    }
    for (let y = 0; y < h; y += 30) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
    }
    
    // Text label
    ctx.fillStyle = 'rgba(255, 255, 255, 0.15)';
    ctx.font = '12px Outfit, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(label + " - Waiting for data", w / 2, h / 2);
}

// WebSocket connection handler
function connectWebSocket() {
    const loc = window.location;
    let wsUri = "";
    if (loc.protocol === "https:") {
        wsUri = "wss:";
    } else {
        wsUri = "ws:";
    }
    wsUri += "//" + loc.host + "/ws";
    
    connBadge.className = "connection-badge connecting";
    connText.innerText = "Connecting...";
    
    ws = new WebSocket(wsUri);
    
    ws.onopen = () => {
        console.log("WebSocket connected.");
    };
    
    ws.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            handleWSMessage(data);
        } catch (e) {
            console.error("Error parsing message: ", e);
        }
    };
    
    ws.onclose = () => {
        connBadge.className = "connection-badge disconnected";
        connText.innerText = "Disconnected";
        appendConsoleLine("System", "WebSocket connection closed. Reconnecting in " + (reconnectInterval/1000) + "s...", "system-msg");
        setTimeout(connectWebSocket, reconnectInterval);
    };
    
    ws.onerror = (err) => {
        console.error("WebSocket error: ", err);
    };
}

function handleWSMessage(msg) {
    const timestamp = new Date().toLocaleTimeString();
    
    switch (msg.type) {
        case "connection":
            connBadge.className = "connection-badge " + msg.status;
            connText.innerText = msg.detail;
            appendConsoleLine("System", msg.detail, "system-msg");
            break;
            
        case "initial_state":
            updateLockState(msg.state.toLowerCase());
            appendConsoleLine("System", "Initial Lock Actuator State: " + msg.state, "system-msg");
            break;
            
        case "status_msg":
            appendConsoleLine("System", msg.message, "system-msg");
            break;
            
        case "raw_log":
            // Filter common categories
            let lineClass = "inf-msg";
            if (msg.message.includes("SYSTEM_BOOT")) lineClass = "boot-msg";
            else if (msg.message.includes("ERR:")) lineClass = "err-msg";
            else if (msg.message.includes("DOOR_UNLOCKED")) lineClass = "rx-msg";
            else if (msg.message.includes("DOOR_LOCKED")) lineClass = "system-msg";
            appendConsoleLine("MCU", msg.message, lineClass);
            break;
            
        case "mcu_event":
            handleMCUEvent(msg, timestamp);
            break;
            
        case "audio_dump":
            handleAudioDump(msg);
            break;
    }
}

function updateLockState(state) {
    // Reset all status classes
    lockWrapper.className = "cave-entrance";
    lockWrapper.classList.add(state);
    
    const landmarkImg = document.getElementById('landmark-svg-img');
    const mc = document.getElementById('mc');
    const mo = document.getElementById('mo');
    
    if (state === "unlocked") {
        lockStateLabel.innerText = "UNLOCKED";
        // Dynamically resolve and set landmark image based on active keyword
        if (landmarkImg) {
            if (activeKeyword.includes('vn')) {
                landmarkImg.setAttribute('href', '/static/images/landmark_vn.png');
            } else if (activeKeyword.includes('en')) {
                landmarkImg.setAttribute('href', '/static/images/landmark_en.png');
            } else {
                landmarkImg.setAttribute('href', '/static/images/landmark_de.png');
            }
        }
        
        if (mc) mc.style.display = 'none';
        if (mo) mo.style.display = 'block';
    } else if (state === "penalty") {
        lockStateLabel.innerText = "LOCKED OUT";
        if (landmarkImg) landmarkImg.removeAttribute('href');
        
        if (mc) mc.style.display = 'block';
        if (mo) mo.style.display = 'none';
    } else {
        lockStateLabel.innerText = "LOCKED";
        if (landmarkImg) landmarkImg.removeAttribute('href');
        
        if (mc) mc.style.display = 'block';
        if (mo) mo.style.display = 'none';
    }
}

function handleMCUEvent(event, timeStr) {
    lastEventTime.innerText = timeStr;
    
    let eventName = "";
    let badgeClass = "badge";
    
    if (event.event === "boot") {
        eventName = "SYSTEM REBOOTED";
        badgeClass += " boot";
        updateLockState("locked");
        
        // Reset diagnostics
        confidenceVal.innerText = "0%";
        confidenceBar.style.width = "0%";
        diagKeyword.innerText = "-";
        diagReason.innerText = "Boot Reset";
        diagZcr.innerText = "0";
        diagSte.innerText = "0";
        
        showFeedback(null);
    } 
    else if (event.event === "unlock") {
        eventName = "ACCESS GRANTED";
        badgeClass += " unlock";
        updateLockState("unlocked");
        
        const confPercent = Math.round(event.confidence * 100);
        confidenceVal.innerText = confPercent + "%";
        confidenceBar.style.width = confPercent + "%";
        confidenceBar.style.background = "linear-gradient(90deg, var(--primary), var(--success))";
        diagKeyword.innerText = "vung_oi_mo_ra_vn / open_sesame_en";
        diagReason.innerText = "Valid Keyword";
        
        showFeedback("Access Granted", "Xác thực thành công. Khóa đã mở!", null);
    } 
    else if (event.event === "lock") {
        eventName = "DOOR LOCKED";
        badgeClass += " lock";
        updateLockState("locked");
        
        showFeedback(null);
    } 
    else if (event.event === "reject") {
        eventName = "ACCESS DENIED";
        badgeClass += " reject";
        
        // Check if penalty was triggered
        if (event.message && event.message.includes("lockout")) {
            updateLockState("penalty");
        } else {
            updateLockState("locked");
        }
        
        const confPercent = Math.round(event.confidence * 100);
        confidenceVal.innerText = confPercent + "%";
        confidenceBar.style.width = confPercent + "%";
        confidenceBar.style.background = "linear-gradient(90deg, var(--warning), var(--danger))";
        
        diagReason.innerText = event.reason.toUpperCase();
        diagZcr.innerText = event.zcr || "0";
        diagSte.innerText = event.ste || "0";
        
        if (event.reason === "mispronunciation") {
            diagKeyword.innerText = "Close Match (>=50%)";
        } else if (event.reason === "incorrect_passphrase") {
            diagKeyword.innerText = "Speech (incorrect)";
        } else {
            diagKeyword.innerText = "Noise / Environment";
        }
        
        // Show feedback (could be low-confidence fallback sent in event)
        if (event.spectral_class && event.feedback) {
            showFeedback(event.spectral_class, event.feedback, null);
        } else {
            // Hide feedback temporarily, it will be populated if audio_dump follows
            showFeedback(null);
        }
    }
    
    lastEventName.innerText = eventName;
    
    // Check if it's lockout
    if (event.event === "reject" && event.reason === "lockout") {
        updateLockState("penalty");
    }
    
    // Add to logs table
    const signatureValid = event.is_valid ? '<span class="verify-badge valid">VALID</span>' : '<span class="verify-badge invalid">INVALID</span>';
    const row = document.createElement('tr');
    row.innerHTML = `
        <td>${timeStr}</td>
        <td><span class="${badgeClass}">${event.event}</span></td>
        <td>${event.counter}</td>
        <td style="font-family: 'JetBrains Mono', monospace; font-size: 0.8rem;">${event.signature}</td>
        <td>${signatureValid}</td>
    `;
    
    // Insert at top
    if (historyBody.firstChild) {
        historyBody.insertBefore(row, historyBody.firstChild);
    } else {
        historyBody.appendChild(row);
    }
    
    // Restrict history rows to 20
    while (historyBody.children.length > 20) {
        historyBody.removeChild(historyBody.lastChild);
    }
}

function handleAudioDump(msg) {
    activeArchiveFile = null; // Reset selection on new live dump
    audioPlayer.src = msg.url;
    audioFilename.innerText = msg.filename + " (Scores: VN: " + msg.scores.vung_oi_mo_ra_vn.toFixed(2) + " EN: " + msg.scores.open_sesame_en.toFixed(2) + ")";
    
    activeKeyword = msg.best_keyword || "vung_oi_mo_ra_vn";
    currentWaveform = msg.waveform;
    currentFFT = msg.fft;
    currentSpectrogram = msg.spectrogram;
    currentPitch = msg.pitch_contour;
    currentEnergy = msg.energy_envelope;
    
    // Plot waveform
    drawWaveform(msg.waveform);
    // Plot FFT
    drawFFT(msg.fft);
    // Plot spectrogram
    if (msg.spectrogram) {
        drawSpectrogram(msg.spectrogram);
    } else {
        drawEmptyCanvas(spectrogramCtx, spectrogramCanvas.width, spectrogramCanvas.height, "2D Spectrogram (0 - 5kHz)");
    }
    
    // Render rejection analysis if provided
    if (msg.spectral_class && msg.feedback) {
        showFeedback(msg.spectral_class, msg.feedback, msg.spectral_metrics);
    } else {
        showFeedback(null);
    }
    
    // Show DTW comparison
    if (msg.spectral_metrics && msg.spectral_metrics.dtw_syllables) {
        showTemplateMatching(msg.spectral_metrics.dtw_score, msg.spectral_metrics.dtw_syllables);
    } else {
        showTemplateMatching(null);
    }
    
    // Reload archive list so new file is visible
    setTimeout(loadArchive, 500);
}

function drawWaveform(wavePoints) {
    const w = waveformCanvas.width;
    const h = waveformCanvas.height;
    const ctx = waveformCtx;
    
    ctx.fillStyle = '#0b0f19';
    ctx.fillRect(0, 0, w, h);
    
    const padLeft = 35;
    const padBottom = 18;
    const padRight = 10;
    const padTop = 10;
    const plotW = w - padLeft - padRight;
    const plotH = h - padTop - padBottom;
    
    // Draw Grid Lines & Labels
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.03)';
    ctx.lineWidth = 1;
    ctx.fillStyle = 'rgba(255, 255, 255, 0.25)';
    ctx.font = '9px Outfit, sans-serif';
    
    // Y-axis amplitude labels (+1.0, 0.0, -1.0)
    const yValues = [1.0, 0.0, -1.0];
    yValues.forEach(val => {
        const y = padTop + (1.0 - val) / 2.0 * plotH;
        ctx.beginPath();
        ctx.moveTo(padLeft, y);
        ctx.lineTo(w - padRight, y);
        ctx.stroke();
        ctx.fillText(val.toFixed(1), 5, y + 3);
    });
    
    // X-axis time labels (Time: 0.0s to 2.5s, ticks every 0.5s)
    const maxTime = 2.5;
    for (let t = 0.5; t < maxTime; t += 0.5) {
        const x = padLeft + (t / maxTime) * plotW;
        ctx.beginPath();
        ctx.moveTo(x, padTop);
        ctx.lineTo(x, h - padBottom);
        ctx.stroke();
        ctx.fillText(t.toFixed(1) + "s", x - 10, h - 4);
    }
    ctx.fillText("0.0s", padLeft - 5, h - 4);
    ctx.fillText("2.5s", w - padRight - 15, h - 4);
    
    // Waveform line
    ctx.beginPath();
    ctx.strokeStyle = 'hsl(199, 89%, 48%)';
    ctx.lineWidth = 1.5;
    
    const sliceWidth = plotW / wavePoints.length;
    let x = padLeft;
    
    for (let i = 0; i < wavePoints.length; i++) {
        // wavePoint normalized [-1.0, 1.0]
        const y = padTop + (1.0 - wavePoints[i]) / 2.0 * plotH;
        
        if (i === 0) {
            ctx.moveTo(x, y);
        } else {
            ctx.lineTo(x, y);
        }
        
        x += sliceWidth;
    }
    
    ctx.stroke();
    
    // Add border shadow glow to the line
    ctx.shadowBlur = 4;
    ctx.shadowColor = 'hsl(199, 89%, 48%)';
    ctx.stroke();
    ctx.shadowBlur = 0; // reset
}

function drawFFT(fftPoints) {
    const w = fftCanvas.width;
    const h = fftCanvas.height;
    const ctx = fftCtx;
    
    ctx.fillStyle = '#0b0f19';
    ctx.fillRect(0, 0, w, h);
    
    // Draw Grid & Labels
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.03)';
    ctx.lineWidth = 1;
    ctx.fillStyle = 'rgba(255, 255, 255, 0.25)';
    ctx.font = '9px Outfit, sans-serif';
    
    // Draw X axis frequency grids (every 1kHz)
    for (let f = 1000; f <= 4000; f += 1000) {
        const x = (f / 5000) * w;
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, h - 15);
        ctx.stroke();
        ctx.fillText(f/1000 + "kHz", x - 10, h - 4);
    }
    ctx.fillText("0Hz", 2, h - 4);
    ctx.fillText("5kHz", w - 25, h - 4);
    
    // Draw Y axis dB grids (from -80dB to 0dB)
    const dbLevels = [-60, -40, -20];
    dbLevels.forEach(db => {
        const norm = (db + 80) / 80;
        const y = h - 15 - norm * (h - 25);
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
        ctx.fillText(db + "dB", w - 32, y - 2);
    });
    
    // Draw FFT Bars
    const plotH = h - 18;
    const barWidth = (w / fftPoints.length) * 0.8;
    const barSpacing = (w / fftPoints.length) * 0.2;
    
    let x = 0;
    
    // Color gradient
    const gradient = ctx.createLinearGradient(0, plotH, 0, 0);
    gradient.addColorStop(0, 'hsl(199, 89%, 48%)');
    gradient.addColorStop(0.5, 'hsl(38, 92%, 50%)');
    gradient.addColorStop(1, 'hsl(346, 84%, 49%)');
    
    ctx.fillStyle = gradient;
    
    for (let i = 0; i < fftPoints.length; i++) {
        // fftPoints are already log-magnitude dB normalized between 0.0 and 1.0
        const barHeight = fftPoints[i] * (plotH - 10);
        const y = plotH - barHeight;
        
        ctx.beginPath();
        ctx.roundRect(x, y, barWidth, barHeight, [1, 1, 0, 0]);
        ctx.fill();
        
        x += barWidth + barSpacing;
    }
}

function appendConsoleLine(source, message, typeClass) {
    const line = document.createElement('div');
    line.className = 'console-line ' + typeClass;
    
    const timeStr = new Date().toLocaleTimeString();
    line.innerHTML = `<span style="color: var(--text-muted)">[${timeStr}]</span> <span style="font-weight: 500">${source}:</span> ${message}`;
    
    consoleBox.appendChild(line);
    
    // Scroll to bottom
    consoleBox.scrollTop = consoleBox.scrollHeight;
    
    // Restrict console lines to 100
    while (consoleBox.children.length > 100) {
        consoleBox.removeChild(consoleBox.firstChild);
    }
}

// Fetch list of historical WAV inferences
async function loadArchive() {
    try {
        const res = await fetch('/api/inferences');
        currentArchiveData = await res.json();
        renderArchiveList();
    } catch (err) {
        console.error("Failed to load archive: ", err);
    }
}

function renderArchiveList() {
    const list = document.getElementById('archive-list');
    const empty = document.getElementById('archive-empty-msg');
    list.innerHTML = "";
    
    let filtered = currentArchiveData;
    if (activeLanguageFilter !== 'all') {
        filtered = currentArchiveData.filter(item => {
            if (activeLanguageFilter === 'vn') return item.keyword.includes('vn');
            if (activeLanguageFilter === 'en') return item.keyword.includes('en');
            if (activeLanguageFilter === 'de') return item.keyword.includes('de');
            return false;
        });
    }
    
    if (!filtered || filtered.length === 0) {
        empty.style.display = "block";
        return;
    }
    empty.style.display = "none";
    
    filtered.forEach(item => {
        const li = document.createElement('li');
        li.className = 'archive-item';
        if (activeArchiveFile === item.path) {
            li.classList.add('selected');
        }
        
        const percent = Math.round(item.score * 100);
        const badgeClass = item.category === "confident" ? "archive-badge confident" : "archive-badge uncertain";
        
        li.innerHTML = `
            <div class="archive-item-info">
                <span class="archive-item-title">${item.keyword}</span>
                <span class="archive-item-meta">${item.timestamp}</span>
            </div>
            <span class="${badgeClass}">${percent}%</span>
        `;
        
        li.addEventListener('click', () => {
            document.querySelectorAll('.archive-item').forEach(el => el.classList.remove('selected'));
            li.classList.add('selected');
            loadArchiveDetails(item.path);
        });
        
        list.appendChild(li);
    });
}

// Load and plot details of a historical file
async function loadArchiveDetails(path) {
    try {
        activeArchiveFile = path;
        appendConsoleLine("Archive", "Loading file: " + path, "system-msg");
        
        const res = await fetch(`/api/inferences/details?path=${encodeURIComponent(path)}`);
        const data = await res.json();
        
        if (data.error) {
            appendConsoleLine("Archive", "Error: " + data.error, "err-msg");
            return;
        }
        
        // Load audio URL into player
        audioPlayer.src = data.url;
        audioFilename.innerText = data.filename + " (Historical Archive)";
        
        // Update UI diagnostics
        const confPercent = Math.round(data.best_score * 100);
        confidenceVal.innerText = confPercent + "%";
        confidenceBar.style.width = confPercent + "%";
        
        if (data.is_confident) {
            confidenceBar.style.background = "linear-gradient(90deg, var(--primary), var(--success))";
            diagReason.innerText = "VALID KEYWORD";
            updateLockState("unlocked");
        } else {
            confidenceBar.style.background = "linear-gradient(90deg, var(--warning), var(--danger))";
            if (data.best_score >= 0.5) {
                diagReason.innerText = "MISPRONUNCIATION";
                updateLockState("locked");
            } else if (data.scores && data.scores.unknown > 0.5) {
                diagReason.innerText = "INCORRECT_PASSPHRASE";
                updateLockState("locked");
            } else {
                diagReason.innerText = "NOISE";
                updateLockState("locked");
            }
        }
        
        diagKeyword.innerText = data.best_keyword;
        diagZcr.innerText = data.zcr || "0";
        diagSte.innerText = data.ste || "0";
        
        activeKeyword = data.best_keyword || "vung_oi_mo_ra_vn";
        currentWaveform = data.waveform;
        currentFFT = data.fft;
        currentSpectrogram = data.spectrogram;
        currentPitch = data.pitch_contour;
        currentEnergy = data.energy_envelope;
        
        // Show spectral feedback
        if (data.spectral_class && data.feedback) {
            showFeedback(data.spectral_class, data.feedback, data.spectral_metrics);
        } else {
            showFeedback(null);
        }
        
        // Show DTW comparison
        if (data.spectral_metrics && data.spectral_metrics.dtw_syllables) {
            showTemplateMatching(data.spectral_metrics.dtw_score, data.spectral_metrics.dtw_syllables);
        } else {
            showTemplateMatching(null);
        }
        
        // Render charts with historical data
        drawWaveform(data.waveform, data.filename);
        drawFFT(data.fft, data.filename);
        if (data.spectrogram) {
            drawSpectrogram(data.spectrogram);
        } else {
            drawEmptyCanvas(spectrogramCtx, spectrogramCanvas.width, spectrogramCanvas.height, "2D Spectrogram (0 - 5kHz)");
        }
        
        appendConsoleLine("Archive", "Plotting waveform and spectrum for " + data.filename, "inf-msg");
    } catch (err) {
        console.error("Failed to load historical details: ", err);
        appendConsoleLine("Archive", "Failed to parse details: " + err, "err-msg");
    }
}

// Show/Hide and format the rejection analysis feedback card
function showFeedback(spectralClass, text, metrics) {
    if (!spectralClass) {
        feedbackCard.style.display = "none";
        return;
    }
    
    feedbackBadge.innerText = spectralClass;
    feedbackBadge.className = "feedback-badge"; // reset
    const sLower = spectralClass.toLowerCase();
    
    if (sLower.includes("silence")) {
        feedbackBadge.classList.add("silence");
    } else if (sLower.includes("hiss") || sLower.includes("noise")) {
        feedbackBadge.classList.add("noise");
    } else if (sLower.includes("passphrase") || sLower.includes("mismatch")) {
        feedbackBadge.classList.add("incorrect");
    } else if (sLower.includes("muffled") || sLower.includes("tempo") || sLower.includes("syllables")) {
        feedbackBadge.classList.add("muffled");
    } else if (sLower.includes("near-match") || sLower.includes("uncertain")) {
        feedbackBadge.classList.add("near-miss");
    } else if (sLower.includes("granted")) {
        feedbackBadge.classList.add("granted");
    } else {
        feedbackBadge.classList.add("silence");
    }
    
    // Description text is omitted per user request to keep UI clean
    
    if (metrics) {
        spectralMetrics.style.display = "grid";
        metricLow.innerText = Math.round(metrics.low_mid_ratio * 100) + "%";
        metricSpeech.innerText = Math.round(metrics.speech_ratio * 100) + "%";
        metricHigh.innerText = Math.round(metrics.high_ratio * 100) + "%";
        metricFlatness.innerText = metrics.flatness.toFixed(3);
        
        if (metrics.speech_dominance !== undefined) {
            metricDominance.innerText = metrics.speech_dominance.toFixed(3);
        } else {
            metricDominance.innerText = "-";
        }
    } else {
        spectralMetrics.style.display = "none";
    }
    
    feedbackCard.style.display = "flex";
}

function showTemplateMatching(score, syllables) {
    if (score === null || !syllables || syllables.length === 0) {
        templateMatchingCard.style.display = "none";
        return;
    }
    
    matchingScoreBadge.innerText = score + "% Match";
    matchingScoreBadge.className = "matching-score-badge"; // reset
    if (score >= 80) {
        matchingScoreBadge.classList.add("high");
    } else if (score < 65) {
        matchingScoreBadge.classList.add("low");
    }
    
    syllablesContainer.innerHTML = "";
    syllables.forEach(s => {
        let barColor = "var(--primary)";
        if (s.score >= 80) barColor = "var(--success)";
        else if (s.score < 65) barColor = "var(--danger)";
        else barColor = "var(--warning)";
        
        const item = document.createElement('div');
        item.className = "syllable-item";
        item.innerHTML = `
            <span class="syl-name">${s.name}</span>
            <div class="syl-bar-wrapper">
                <div class="syl-bar" style="width: ${s.score}%; background: ${barColor}"></div>
            </div>
            <span class="syl-pct">${s.score}%</span>
        `;
        syllablesContainer.appendChild(item);
    });
    
    templateMatchingCard.style.display = "block";
}

function drawSpectrogram(matrix) {
    const w = spectrogramCanvas.width;
    const h = spectrogramCanvas.height;
    const ctx = spectrogramCtx;
    
    ctx.fillStyle = '#0b0f19';
    ctx.fillRect(0, 0, w, h);
    
    const rows = matrix.length;
    const cols = matrix[0].length;
    const cellWidth = w / cols;
    const cellHeight = h / rows;
    
    function getPlasmaColor(v) {
        let r, g, b;
        if (v < 0.25) {
            let t = v / 0.25;
            r = Math.round(13 + t * (77 - 13));
            g = Math.round(8 + t * (6 - 8));
            b = Math.round(135 + t * (167 - 135));
        } else if (v < 0.5) {
            let t = (v - 0.25) / 0.25;
            r = Math.round(77 + t * (156 - 77));
            g = Math.round(6 + t * (23 - 6));
            b = Math.round(167 + t * (158 - 167));
        } else if (v < 0.75) {
            let t = (v - 0.5) / 0.25;
            r = Math.round(156 + t * (225 - 156));
            g = Math.round(23 + t * (100 - 23));
            b = Math.round(158 + t * (34 - 158));
        } else {
            let t = (v - 0.75) / 0.25;
            r = Math.round(225 + t * (240 - 225));
            g = Math.round(100 + t * (249 - 100));
            b = Math.round(34 + t * (141 - 34));
        }
        return `rgb(${r}, ${g}, ${b})`;
    }
    
    for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
            const val = matrix[r][c];
            ctx.fillStyle = getPlasmaColor(val);
            const y = h - (r + 1) * cellHeight;
            const x = c * cellWidth;
            ctx.fillRect(x, y, cellWidth + 0.5, cellHeight + 0.5);
        }
    }
    
    // Draw frequency axes ticks
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.08)';
    ctx.lineWidth = 1;
    ctx.fillStyle = 'rgba(255, 255, 255, 0.4)';
    ctx.font = '9px Outfit, sans-serif';
    ctx.textAlign = 'left';
    
    const ticks = [250, 500, 1000, 2000, 4000];
    ticks.forEach(freq => {
        const ratio = (Math.log10(freq) - Math.log10(80)) / (Math.log10(5000) - Math.log10(80));
        const y = h - ratio * h;
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
        
        const label = freq >= 1000 ? (freq / 1000) + " kHz" : freq + " Hz";
        ctx.fillText(label, 5, y - 3);
    });
    
    // Draw Energy envelope overlay if checked
    if (chkEnergy.checked && currentEnergy && currentEnergy.length > 0) {
        ctx.beginPath();
        ctx.strokeStyle = '#3b82f6';
        ctx.lineWidth = 1.5;
        ctx.setLineDash([4, 4]);
        
        const stepX = w / currentEnergy.length;
        for (let i = 0; i < currentEnergy.length; i++) {
            const valClamped = Math.max(0, Math.min(5000, currentEnergy[i]));
            const y = h - (valClamped / 5000) * h;
            const x = i * stepX;
            if (i === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        }
        ctx.stroke();
        ctx.setLineDash([]);
        
        // Draw Energy Y-axis scale on the right side
        ctx.strokeStyle = 'rgba(59, 130, 246, 0.2)';
        ctx.fillStyle = '#3b82f6';
        ctx.font = '9px Outfit, sans-serif';
        ctx.textAlign = 'right';
        
        const energyTicks = [1000, 2000, 3000, 4000];
        energyTicks.forEach(val => {
            const y = h - (val / 5000) * h;
            ctx.beginPath();
            ctx.moveTo(w - 30, y);
            ctx.lineTo(w, y);
            ctx.stroke();
            ctx.fillText(val.toString(), w - 5, y - 3);
        });
        
        ctx.fillText("Energy", w - 5, h - 8);
        ctx.textAlign = 'left'; // reset
    }
    
    // Draw Pitch overlay if checked
    if (chkPitch.checked && currentPitch && currentPitch.length > 0) {
        ctx.beginPath();
        ctx.strokeStyle = '#10b981';
        ctx.lineWidth = 2.5;
        ctx.shadowBlur = 4;
        ctx.shadowColor = '#10b981';
        
        const stepX = w / currentPitch.length;
        let drawing = false;
        
        for (let i = 0; i < currentPitch.length; i++) {
            const f = currentPitch[i];
            const x = i * stepX;
            if (f > 0 && f <= 5000) {
                const fClamped = Math.max(80, Math.min(5000, f));
                const ratio = (Math.log10(fClamped) - Math.log10(80)) / (Math.log10(5000) - Math.log10(80));
                const y = h - ratio * h;
                if (!drawing) {
                    ctx.moveTo(x, y);
                    drawing = true;
                } else {
                    ctx.lineTo(x, y);
                }
            } else {
                if (drawing) {
                    ctx.stroke();
                    ctx.beginPath();
                    drawing = false;
                }
            }
        }
        if (drawing) {
            ctx.stroke();
        }
        ctx.shadowBlur = 0;
        
        ctx.fillStyle = '#10b981';
        ctx.fillText("Pitch (F0)", w - 50, 15);
    }
}
