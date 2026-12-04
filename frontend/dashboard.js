const { createApp, ref, computed, onMounted, onUnmounted } = Vue;

createApp({
  setup() {
    const paperAccount = ref(null), paperStatus = ref(''), paperBusy = ref(false), paperRunning = ref(false);
    const voiceStatus = ref('Disconnected'), voiceActive = ref(false), voiceTranscript = ref([]);
    let paperTimer, paperCycles = 0, peer, microphone, voiceChannel, voiceAudio, voiceTimeout, voiceAbort, voiceLimit;
    let voiceGeneration = 0;
    async function loadPaper() {
      const r = await fetch('/api/paper-account');
      if (r.ok) paperAccount.value = await r.json();
    }
    async function paperCycle() {
      if (paperBusy.value) return;
      paperBusy.value = true;
      paperStatus.value = 'Checking current chart with the Decision API…';
      try {
        const r = await fetch('/api/paper-cycle', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(captureSnapshot())});
        const data = await r.json();
        if (!r.ok) throw new Error(data.detail || 'Paper cycle failed.');
        paperAccount.value = data.account;
        paperStatus.value = data.duplicate ? 'This completed bar was already processed; no new model call.' :
          data.stopped ? 'Stopped.' : data.result.error?.message || data.result.reason;
        if (!data.ok) paperRunning.value = false;
      } catch (e) {paperStatus.value = e.message; paperRunning.value = false;}
      finally {
        paperBusy.value = false;
        if (paperRunning.value && ++paperCycles >= 5) {
          paperRunning.value = false;
          paperStatus.value += ' Five-cycle limit reached.';
        }
        if (paperRunning.value) paperTimer = setTimeout(paperCycle, 60000);
      }
    }
    function startPaper() {paperCycles = 0; paperRunning.value = true; paperCycle();}
    async function stopPaper() {
      paperRunning.value = false; clearTimeout(paperTimer);
      const r = await fetch('/api/paper-stop', {method:'POST'});
      paperStatus.value = r.ok ? 'Stopped. Pending orders stay saved; in-flight decisions cannot queue new orders.' : 'Stop failed; retry.';
    }
    function stopVoice(message = 'Disconnected') {
      voiceGeneration++;
      voiceActive.value = false;
      clearTimeout(voiceTimeout); clearTimeout(voiceLimit); voiceAbort?.abort();
      voiceChannel?.close(); peer?.close(); microphone?.getTracks().forEach(t=>t.stop());
      if (voiceAudio) voiceAudio.srcObject = null;
      peer = microphone = voiceChannel = voiceAudio = null;
      voiceActive.value = false; voiceStatus.value = message;
    }
    async function startVoice() {
      if (voiceActive.value) return;
      const generation = ++voiceGeneration;
      voiceActive.value = true; voiceStatus.value = 'Requesting microphone…';
      try {
        const snapshot = captureSnapshot();
        voiceTimeout = setTimeout(()=>stopVoice('Voice connection timed out. Retry.'), 45000);
        const stream = await navigator.mediaDevices.getUserMedia({audio:true});
        if (generation !== voiceGeneration) {stream.getTracks().forEach(t=>t.stop()); return;}
        microphone = stream;
        peer = new RTCPeerConnection();
        voiceAudio = new Audio(); voiceAudio.autoplay = true;
        peer.ontrack = e => {voiceAudio.srcObject = e.streams[0]; voiceAudio.play().catch(()=>stopVoice('Audio playback blocked. Reconnect with a click.'));};
        peer.onconnectionstatechange = () => {
          if (!peer) return;
          if (['failed','disconnected','closed'].includes(peer.connectionState)) stopVoice('Voice connection lost. Reconnect to continue.');
        };
        stream.getTracks().forEach(track=>peer.addTrack(track,stream));
        voiceChannel = peer.createDataChannel('oai-events');
        voiceChannel.onopen = () => {
          clearTimeout(voiceTimeout);
          voiceStatus.value = `Connected · chart captured ${snapshot.captured_at}. Speak now.`;
          voiceLimit = setTimeout(()=>stopVoice('Five-minute voice session ended. Reconnect for fresh chart context.'),300000);
        };
        voiceChannel.onclose = () => {if (voiceActive.value) stopVoice('Voice session ended.');};
        voiceChannel.onmessage = e => {
          try {
            const event = JSON.parse(e.data);
            if (event.type === 'error') {stopVoice(event.error?.message || 'Voice service error.'); return;}
            if (event.type === 'response.output_audio_transcript.done') {
              voiceTranscript.value.push(event.transcript); voiceTranscript.value = voiceTranscript.value.slice(-20);
            }
          } catch (_) { /* Non-JSON transport events are ignored. */ }
        };
        await peer.setLocalDescription(await peer.createOffer());
        voiceAbort = new AbortController();
        const r = await fetch('/api/voice',{method:'POST',headers:{'Content-Type':'application/json'},
          signal:voiceAbort.signal,body:JSON.stringify({sdp:peer.localDescription.sdp,snapshot})});
        if (generation !== voiceGeneration) return;
        if (!r.ok) {const data=await r.json(); throw new Error(data.error?.message || 'Voice provider unavailable.');}
        await peer.setRemoteDescription({type:'answer',sdp:await r.text()});
      } catch(e) {if (generation === voiceGeneration) stopVoice(e.message);}
    }
    const chartElement = ref(null);
    const strategyChartElement = ref(null);
    const strategySource = ref("recorded");
    const shortWindow = ref(2);
    const longWindow = ref(3);
    const startingCash = ref(1000);
    const strategyResult = ref(null);
    const strategyStatus = ref("");
    const strategyBusy = ref(false);
    let strategyChart, strategyPrice, shortLine, longLine, strategyMarkers;
    const money = value => new Intl.NumberFormat("en-US", {style: "currency", currency: "USD"}).format(value);
    const fillFor = id => strategyResult.value?.fills.find(fill => fill.order_id === id);

    async function runStrategy() {
      if (shortWindow.value >= longWindow.value) {
        strategyStatus.value = "Short SMA must be smaller than long SMA.";
        return;
      }
      strategyBusy.value = true;
      strategyStatus.value = "";
      try {
        const response = await fetch("/api/backtest", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({short: shortWindow.value, long: longWindow.value,
            initial_cash: startingCash.value, source: strategySource.value}),
        });
        const result = await response.json();
        if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Check strategy inputs.");
        strategyResult.value = result;
        strategyPrice.setData(result.candles);
        shortLine.setData(result.indicators.map(row => row.short == null ? {time: row.time} : {time: row.time, value: row.short}));
        longLine.setData(result.indicators.map(row => row.long == null ? {time: row.time} : {time: row.time, value: row.long}));
        strategyMarkers.setMarkers(result.indicators.filter(row => row.signal).map(row => ({
          time: row.time, position: row.signal === "buy" ? "belowBar" : "aboveBar",
          shape: row.signal === "buy" ? "arrowUp" : "arrowDown",
          color: row.signal === "buy" ? "#3ac49c" : "#f17785", text: row.signal,
        })));
        strategyChart.timeScale().fitContent();
        strategyStatus.value = "Backtest saved. Each run starts a new simulated account.";
      } catch (error) {
        strategyStatus.value = error.message;
      } finally {
        strategyBusy.value = false;
      }
    }
    const mode = ref("sample");
    const status = ref("Connecting");
    const source = ref(null);
    const receipt = ref(null);
    const connectionResult = ref("");
    const candles = ref([]);
    const selectedTime = ref(null);
    const minutes = ref(1);
    const draftMinutes = ref(1);
    const durationLabel = computed(() => `${minutes.value}-minute candles`);
    const replayTime = ref("—");
    const replayStart = ref("");
    const replayEnd = ref("");
    const now = ref(Date.now());
    const latest = ref(null);
    const count = ref(0);
    const reviewBusy = ref(false);
    const reviewStatus = ref("");
    const reviewResult = ref(null);
    const chartAssessment = ref(null);
    const chartKey = snapshot => JSON.stringify([snapshot.symbol, snapshot.source, snapshot.minutes,
      snapshot.short, snapshot.long, snapshot.candles]);
    const currentChartKey = () => chartKey({symbol:'AAPL',source:mode.value,minutes:minutes.value,
      short:shortWindow.value,long:longWindow.value,candles:candles.value.map(
        ({time,open,high,low,close,volume,complete})=>({time,open,high,low,close,volume,complete}))});
    const visibleAssessment = computed(()=>chartAssessment.value?.key === currentChartKey()
      ? chartAssessment.value : null);
    function bindAssessment(request, result, viewGeneration) {
      const assessment = result.current_assessment;
      if (!assessment?.ok) return false;
      if (viewGeneration !== generation || chartKey(request) !== currentChartKey() ||
          assessment.snapshot_id !== result.snapshot_id || assessment.symbol !== request.symbol ||
          assessment.source !== request.source || assessment.chart_time !== request.candles.at(-1).time) return false;
      chartAssessment.value = {key:chartKey(request),assessment,image:request.image};
      reviewResult.value = result;
      return true;
    }
    const conversationId = ref(null);
    const chatTurns = ref([]);
    const chatQuestion = ref("");
    const chatStatus = ref("");
    const scanTickers = ref("AAPL, MSFT, NVDA, AMZN, GOOGL");
    const scanCutoff = ref("");
    const scanResult = ref(null);
    const scanBusy = ref(false);
    const scanLoading = ref(true);
    const scanStatus = ref("");
    const candidateLimit = ref(3);
    const agentsResult = ref(null);
    const agentsBusy = ref(false);
    const agentsStatus = ref("");
    const sessionInterval = ref(60);
    const maximumCycles = ref(5);
    const sessionCallLimit = ref(20);
    const sessionState = ref(null);
    const activityRows = ref([]);
    const activityCategory = ref("all");
    const filteredActivity = computed(() => activityRows.value.filter(row =>
      activityCategory.value === "all" || row.kind === activityCategory.value));
    let agentsPoll;
    const candidateFor = id => agentsResult.value?.scan_id === scanResult.value?.id
      ? agentsResult.value.candidates.find(candidate => candidate.capture_id === id) : null;

    async function pollAgentRun(id) {
      clearTimeout(agentsPoll);
      try {
        const response = await fetch(`/api/agent-runs/${id}`);
        if (!response.ok) throw new Error("Could not retrieve the agent run.");
        const result = await response.json();
        if (result.scan_id !== scanResult.value?.id) {
          agentsBusy.value = false;
          agentsResult.value = null;
          return;
        }
        agentsResult.value = result;
        agentsStatus.value = "Agents: " + agentsResult.value.status;
        agentsBusy.value = !["complete", "error", "interrupted"].includes(agentsResult.value.status);
        if (agentsBusy.value) agentsPoll = setTimeout(() => pollAgentRun(id), 500);
      } catch (error) {
        agentsBusy.value = false;
        agentsStatus.value = error.message;
      }
    }

    async function pollSession(id) {
      clearTimeout(agentsPoll);
      try {
        const response = await fetch(`/api/sessions/${id}`);
        if (response.status === 404) {
          agentsBusy.value = false;
          agentsStatus.value = "Saved session is unavailable.";
          return;
        }
        if (!response.ok) throw new Error("Could not retrieve the session.");
        const result = await response.json();
        if (result.scan_id !== scanResult.value?.id) { agentsBusy.value = false; return; }
        sessionState.value = result;
        agentsResult.value = result.current_run;
        agentsStatus.value = "Session: " + result.status;
        const activityResponse = await fetch(`/api/sessions/${id}/activity`);
        if (!activityResponse.ok) throw new Error("Could not retrieve the activity log.");
        activityRows.value = await activityResponse.json();
        agentsBusy.value = !["complete", "stopped", "limit_reached", "failed", "interrupted"].includes(result.status);
        if (agentsBusy.value) agentsPoll = setTimeout(() => pollSession(id), 500);
      } catch (error) {
        agentsStatus.value = error.message;
        agentsBusy.value = !!sessionState.value &&
          !["complete", "stopped", "limit_reached", "failed", "interrupted"].includes(sessionState.value.status);
        if (agentsBusy.value) agentsPoll = setTimeout(() => pollSession(id), 1000);
      }
    }

    async function stopSession() {
      if (!sessionState.value) return;
      try {
        const response = await fetch(`/api/sessions/${sessionState.value.id}/stop`, {method:"POST"});
        if (!response.ok) throw new Error("Stop request failed. Retry Stop.");
        await pollSession(sessionState.value.id);
      } catch (error) { agentsStatus.value = error.message; }
    }

    async function runScanAgents(once = true) {
      agentsBusy.value = true;
      agentsStatus.value = "Starting session…";
      try {
        const response = await fetch(`/api/scans/${scanResult.value.id}/sessions?once=${once}`, {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({candidate_limit: candidateLimit.value,
            interval_seconds: sessionInterval.value, maximum_cycles: maximumCycles.value,
            call_limit: sessionCallLimit.value}),
        });
        const result = await response.json();
        if (!response.ok) throw new Error(JSON.stringify(result.detail));
        sessionState.value = result;
        localStorage.setItem("stocks.cycleSession", result.id);
        await pollSession(result.id);
      } catch (error) {
        agentsBusy.value = false;
        agentsStatus.value = error.message;
      }
    }
    let chart, price, volume, socket, retry, clock;
    let generation = 0;
    let minuteRows = [];
    let chartTime = 0;

    async function loadScan() {
      try {
        const defaults = await fetch("/api/scans/defaults").then(response => response.json());
        if (defaults.cutoff_ms) scanCutoff.value = new Date(defaults.cutoff_ms).toISOString().slice(0, 16);
        const id = localStorage.getItem("stocks.scan") || defaults.latest_scan_id;
        if (id) {
          const response = await fetch(`/api/scans/${id}`);
          if (response.ok) {
            scanResult.value = await response.json();
            scanTickers.value = scanResult.value.settings.tickers.join(", ");
            scanCutoff.value = new Date(scanResult.value.settings.cutoff).toISOString().slice(0, 16);
            localStorage.setItem("stocks.scan", id);
            const sessionId = localStorage.getItem("stocks.cycleSession");
            const runId = localStorage.getItem("stocks.agentRun");
            if (sessionId) await pollSession(sessionId);
            else if (runId) await pollAgentRun(runId);
          }
        }
      } catch (error) { scanStatus.value = error.message; }
      finally { scanLoading.value = false; }
    }

    function renderScanImage(capture) {
      const container = document.createElement("div");
      Object.assign(container.style, {position: "fixed", left: "-10000px", width: "1000px", height: "420px"});
      document.body.appendChild(container);
      let savedChart;
      try {
        savedChart = LightweightCharts.createChart(container, {
          width: 1000, height: 420,
          layout: {background: {color: "#101823"}, textColor: "#a6b7cb"},
          timeScale: {timeVisible: true}, rightPriceScale: {minimumWidth: 65},
        });
        const series = savedChart.addSeries(LightweightCharts.CandlestickSeries);
        series.setData(capture.bars.map(bar => bar.missing ? {time: bar.time} :
          {time: bar.time, open: bar.open, high: bar.high, low: bar.low, close: bar.close}));
        const volumes = savedChart.addSeries(LightweightCharts.HistogramSeries, {
          priceFormat: {type: "volume"},
        }, 1);
        volumes.setData(capture.bars.map(bar => bar.volume == null ? {time: bar.time} :
          {time: bar.time, value: bar.volume, color: "#21876d"}));
        savedChart.timeScale().fitContent();
        const image = document.createElement("canvas");
        image.width = 1000;
        image.height = 590;
        const canvas = image.getContext("2d");
        canvas.fillStyle = "#101823";
        canvas.fillRect(0, 0, 1000, 590);
        canvas.fillStyle = "#edf4ff";
        canvas.font = "18px system-ui";
        canvas.fillText(`${capture.symbol} · 1-minute bars · cutoff ${utc(capture.cutoff_ms)}`, 18, 28);
        canvas.font = "14px system-ui";
        canvas.fillText(capture.synthetic ? "SYNTHETIC TEST DATA" : capture.dataset, 18, 52);
        canvas.drawImage(savedChart.takeScreenshot(), 0, 65);
        const missing = capture.missing_bar_times.map(time => utc(time * 1000)).join(", ");
        const freshness = capture.latest_source_ms === null ? "MISSING recordings" :
          capture.stale_at_cutoff ? "STALE" : "Recent at cutoff";
        canvas.fillText(`${freshness} · source age ${capture.source_age_seconds_at_cutoff ?? "unknown"}s · ${missing ? "MISSING " + missing : "Both minute bars observed"}`, 18, 510);
        canvas.fillText(`Bars: ${capture.bars.map(bar => utc(bar.time * 1000)).join(" / ")}`, 18, 535);
        canvas.fillText(`Capture ${capture.id}`, 18, 560);
        canvas.fillText(capture.coverage, 18, 582);
        return image.toDataURL("image/png");
      } finally {
        savedChart?.remove();
        container.remove();
      }
    }

    async function saveScanImages() {
      scanBusy.value = true;
      try {
        for (const capture of scanResult.value.captures) {
          if (capture.image_ready) continue;
          const response = await fetch(`/api/captures/${capture.id}/image`, {
            method: "PUT", headers: {"Content-Type": "application/json"},
            body: JSON.stringify({image: renderScanImage(capture)}),
          });
          const result = await response.json();
          if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Could not save chart image.");
          Object.assign(capture, result);
        }
        scanStatus.value = "Scan saved. Images and bars are frozen at the recorded cutoff.";
      } catch (error) {
        scanStatus.value = error.message;
      } finally {
        scanBusy.value = false;
      }
    }

    async function createScan() {
      scanBusy.value = true;
      scanStatus.value = "";
      try {
        const response = await fetch("/api/scans", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({id: crypto.randomUUID(), cutoff: scanCutoff.value + ":00Z",
            tickers: scanTickers.value.split(",").map(ticker => ticker.trim().toUpperCase())}),
        });
        const result = await response.json();
        if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
        clearTimeout(agentsPoll);
        agentsResult.value = null;
        agentsStatus.value = "";
        sessionState.value = null;
        activityRows.value = [];
        localStorage.removeItem("stocks.cycleSession");
        localStorage.removeItem("stocks.agentRun");
        scanResult.value = result;
        localStorage.setItem("stocks.scan", result.id);
        await saveScanImages();
      } catch (error) {
        scanStatus.value = error.message;
      } finally {
        scanBusy.value = false;
      }
    }

    function captureSnapshot() {
      // Image and values are captured synchronously before live callbacks run.
      const image = chart.takeScreenshot().toDataURL("image/png");
      const captured = candles.value.map(({time, open, high, low, close, volume, complete}) =>
        ({time, open, high, low, close, volume, complete}));
      return {image, candles: captured, captured_at: new Date().toISOString(),
        source: mode.value, symbol: "AAPL", minutes: minutes.value,
        short: shortWindow.value, long: longWindow.value};
    }

    async function newChat() {
      const response = await fetch("/api/conversations", {method: "POST"});
      if (!response.ok) throw new Error("Could not start a conversation.");
      const body = await response.json();
      localStorage.setItem("stocks.conversation", body.id);
      conversationId.value = body.id;
      chatTurns.value = [];
      chartAssessment.value = null;
      reviewResult.value = null;
      chatStatus.value = "New conversation started.";
    }

    async function loadConversation() {
      try {
        const saved = localStorage.getItem("stocks.conversation");
        if (!saved) return await newChat();
        const response = await fetch(`/api/conversations/${saved}`);
        if (response.status === 404) return await newChat();
        if (!response.ok) throw new Error("Could not load conversation history.");
        const body = await response.json();
        conversationId.value = body.id;
        chatTurns.value = body.turns;
      } catch (error) {
        chatStatus.value = error.message;
      }
    }

    async function startNewChat() {
      try { await newChat(); } catch (error) { chatStatus.value = error.message; }
    }

    async function sendChat() {
      if (!chatQuestion.value.trim() || !conversationId.value) return;
      reviewBusy.value = true;
      chatStatus.value = "Reviewing the captured chart…";
      const question = chatQuestion.value.trim();
      try {
        const request = {request_id: crypto.randomUUID(), question, snapshot: captureSnapshot()};
        const viewGeneration = generation;
        const response = await fetch(`/api/conversations/${conversationId.value}/messages`, {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify(request),
        });
        const result = await response.json();
        if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Chat request failed.");
        chatTurns.value.push({id: request.request_id, question, snapshot: request.snapshot, result});
        const applied = bindAssessment(request.snapshot, result, viewGeneration);
        chatQuestion.value = "";
        chatStatus.value = result.ok ? (result.current_assessment?.ok && !applied
          ? 'Response saved for the earlier snapshot. Current chart unchanged.' : 'Response received.')
          : "Request returned an error. See the tool results.";
      } catch (error) {
        chatStatus.value = error.message;
      } finally {
        reviewBusy.value = false;
      }
    }

    async function assessSnapshot() {
      reviewBusy.value = true;
      reviewResult.value = null;
      reviewStatus.value = "";
      try {
        const request = captureSnapshot();
        const viewGeneration = generation;
        const response = await fetch("/api/chart-review", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify(request),
        });
        const result = await response.json();
        const sameView = viewGeneration === generation && chartKey(request) === currentChartKey();
        if (sameView) reviewResult.value = result;
        bindAssessment(request,result,viewGeneration);
        reviewStatus.value = !sameView ? 'Response belongs to an earlier snapshot. Current chart unchanged.'
          : response.ok && result.ok ? "Assessment complete." : "Assessment returned an error. See details below.";
      } catch (error) {
        reviewStatus.value = error.message;
      } finally {
        reviewBusy.value = false;
      }
    }

    const utc = (milliseconds) => milliseconds == null ? "—" :
      new Date(milliseconds).toISOString().replace(".000Z", "Z");
    const selected = computed(() =>
      candles.value.find(candle => candle.time === selectedTime.value) ?? latest.value);

    async function checkConnection() {
      try {
        const response = await fetch("/api/health");
        if (!response.ok) {
          connectionResult.value = `HTTP ${response.status} · FastAPI unavailable`;
          return;
        }
        const body = await response.json();
        connectionResult.value = `HTTP ${response.status} · status: ${body.status}`;
      } catch {
        connectionResult.value = "Connection unavailable";
      }
    }

    const age = computed(() => {
      if (source.value === null) return "—";
      const seconds = Math.max(0, Math.floor((now.value - source.value) / 1000));
      if (seconds < 60) return `${seconds}s`;
      if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
      return `${Math.floor(seconds / 3600)}h ${Math.floor(seconds / 60) % 60}m`;
    });

    const candleLabel = computed(() => {
      if (!latest.value) return "USD";
      const state = latest.value.complete ? "Complete" : "In progress";
      return `${state} · $${latest.value.close.toFixed(2)}`;
    });

    const volumeLabel = computed(() => latest.value?.volume != null
      ? `Observed volume · ${latest.value.volume.toLocaleString()} shares`
      : "Volume unavailable for latest candle");

    function aggregateCandles() {
      if (minutes.value === 1) return minuteRows;
      const seconds = minutes.value * 60;
      const groups = new Map();
      for (const candle of minuteRows) {
        const day = Math.floor(candle.time / 86400) * 86400;
        const time = day + Math.floor((candle.time - day) / seconds) * seconds;
        const group = groups.get(time);
        if (!group) {
          groups.set(time, { ...candle, time, observedMinutes: 1,
            complete: Math.min(time + seconds, day + 86400) <= chartTime });
          continue;
        }
        group.high = Math.max(group.high, candle.high);
        group.low = Math.min(group.low, candle.low);
        group.close = candle.close;
        group.volume = group.volume == null || candle.volume == null
          ? null : group.volume + candle.volume;
        group.observedMinutes++;
      }
      return [...groups.values()];
    }

    function applyDuration() {
      if (!Number.isInteger(draftMinutes.value) || draftMinutes.value < 1 ||
          draftMinutes.value > 1440 || minutes.value === draftMinutes.value) return;
      minutes.value = draftMinutes.value;
      selectedTime.value = null;
      draw(true);
    }

    function draw(fit = false) {
      const rows = aggregateCandles();
      const first = !count.value;
      candles.value = rows;
      latest.value = rows.at(-1) ?? null;
      count.value = rows.length;
      price.setData(rows.map(({ time, open, high, low, close }) =>
        ({ time, open, high, low, close })));
      volume.setData(rows.map(({ time, volume, open, close }) => volume == null
        ? { time }
        : { time, value: volume, color: close >= open ? "#21876d" : "#a4515d" }));
      if ((first || fit) && rows.length) chart.timeScale().fitContent();
    }

    async function connect(nextMode) {
      const request = ++generation;
      clearTimeout(retry);
      const previous = socket;
      socket = null;
      previous?.close();
      mode.value = nextMode;
      status.value = nextMode === "live" ? "Connecting" : "Loading";
      source.value = null;
      receipt.value = null;
      selectedTime.value = null;
      replayTime.value = "—";
      minuteRows = [];
      draw();
      if (nextMode === "sample") {
        try {
          const response = await fetch("/api/history");
          if (!response.ok) throw new Error("Sample request failed");
          const rows = await response.json();
          if (request !== generation) return;
          minuteRows = rows.map(row => ({ ...row, time: Date.parse(row.timestamp) / 1000, complete: true }));
          chartTime = (minuteRows.at(-1)?.time ?? 0) + 60;
          draw();
          status.value = "Synthetic sample";
        } catch {
          if (request === generation) status.value = "Sample unavailable";
        }
        return;
      }
      const protocol = location.protocol === "https:" ? "wss:" : "ws:";
      const url = new URL(`${protocol}//${location.host}/ws/${nextMode}`);
      if (nextMode === "replay") {
        const start = replayStart.value ? Date.parse(replayStart.value + "Z") : null;
        const end = replayEnd.value ? Date.parse(replayEnd.value + "Z") : null;
        if (start !== null && end !== null && start >= end) {
          status.value = "Invalid replay range";
          return;
        }
        if (start !== null) url.searchParams.set("start_ms", start);
        if (end !== null) url.searchParams.set("end_ms", end);
      }
      const connection = new WebSocket(url);
      socket = connection;
      connection.onmessage = ({ data }) => {
        if (socket !== connection) return;
        const update = JSON.parse(data);
        status.value = update.status;
        source.value = update.source_ms;
        receipt.value = update.received_ms;
        if (update.replay_ms !== null) replayTime.value = new Date(update.replay_ms).toISOString();
        minuteRows = update.candles;
        chartTime = (nextMode === "replay" ? update.received_ms : update.server_ms) / 1000;
        draw();
      };
      connection.onclose = () => {
        if (socket !== connection ||
            ["Replay finished", "No recordings yet", "Invalid replay range"].includes(status.value)) return;
        status.value = "Dashboard disconnected";
        if (nextMode === "live") retry = setTimeout(() => connect("live"), 3000);
      };
    }

    onMounted(() => {
      strategyChart = LightweightCharts.createChart(strategyChartElement.value, {
        autoSize: true, layout: {background: {color: "#101823"}, textColor: "#a6b7cb"},
        timeScale: {timeVisible: true},
      });
      strategyPrice = strategyChart.addSeries(LightweightCharts.CandlestickSeries);
      shortLine = strategyChart.addSeries(LightweightCharts.LineSeries, {color: "#67b7ff", lineWidth: 2});
      longLine = strategyChart.addSeries(LightweightCharts.LineSeries, {color: "#ffb865", lineWidth: 2});
      strategyMarkers = LightweightCharts.createSeriesMarkers(strategyPrice, []);
      chart = LightweightCharts.createChart(chartElement.value, {
        autoSize: true,
        layout: { background: { color: "#101823" }, textColor: "#a6b7cb" },
        grid: { vertLines: { color: "#1c293a" }, horzLines: { color: "#1c293a" } },
        timeScale: { timeVisible: true, secondsVisible: false, rightOffset: 4 },
      });
      price = chart.addSeries(LightweightCharts.CandlestickSeries, {
        upColor: "#3ac49c", downColor: "#f17785", borderVisible: false,
        wickUpColor: "#3ac49c", wickDownColor: "#f17785",
      });
      volume = chart.addSeries(LightweightCharts.HistogramSeries, {
        priceFormat: { type: "volume" },
      }, 1);
      chart.subscribeClick(({ time }) => {
        if (typeof time === "number") selectedTime.value = time;
      });
      clock = setInterval(() => { now.value = Date.now(); }, 1000);
      connect("sample");
      loadConversation();
      loadScan();
    });

    onUnmounted(() => {
      clearTimeout(paperTimer); stopVoice();
      const active = socket;
      socket = null;
      active?.close();
      clearTimeout(retry);
      clearInterval(clock);
      clearTimeout(agentsPoll);
      chart?.remove();
      strategyChart?.remove();
    });

    onMounted(loadPaper);
    return {paperAccount,paperStatus,paperBusy,paperRunning,paperCycle,startPaper,stopPaper,
      voiceStatus,voiceActive,voiceTranscript,startVoice,stopVoice,
      chartElement, mode, status, age, replayTime, candleLabel, volumeLabel,
      count, connect, source, receipt, utc, candles, selected, selectedTime,
      checkConnection, connectionResult, replayStart, replayEnd,
      minutes, draftMinutes, durationLabel, applyDuration,
      strategyChartElement, strategySource, shortWindow, longWindow, startingCash,
      strategyResult, strategyStatus, strategyBusy, runStrategy, money, fillFor,
      reviewBusy, reviewStatus, reviewResult, assessSnapshot, visibleAssessment,
      conversationId, chatTurns, chatQuestion, chatStatus, sendChat, startNewChat,
      scanTickers, scanCutoff, scanResult, scanBusy, scanLoading, scanStatus, createScan, saveScanImages,
      candidateLimit, agentsResult, agentsBusy, agentsStatus, runScanAgents, candidateFor,
      sessionInterval, maximumCycles, sessionCallLimit, sessionState, stopSession,
      activityRows, activityCategory, filteredActivity };
  },
}).mount("#app");
