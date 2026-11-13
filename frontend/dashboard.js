const { createApp, ref, computed, onMounted, onUnmounted } = Vue;

createApp({
  setup() {
    const chartElement = ref(null);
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
    let chart, price, volume, socket, retry, clock;
    let generation = 0;
    let minuteRows = [];
    let chartTime = 0;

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
    });

    onUnmounted(() => {
      const active = socket;
      socket = null;
      active?.close();
      clearTimeout(retry);
      clearInterval(clock);
      chart?.remove();
    });

    return { chartElement, mode, status, age, replayTime, candleLabel, volumeLabel,
      count, connect, source, receipt, utc, candles, selected, selectedTime,
      checkConnection, connectionResult, replayStart, replayEnd,
      minutes, draftMinutes, durationLabel, applyDuration };
  },
}).mount("#app");
