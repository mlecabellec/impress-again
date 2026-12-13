/* impress-again Client Runtime
 * Initializes impress.js, slide links, PlantUML, Graphviz WASM, Mermaid,
 * Dynamic CSV Tables, D3.js charts & custom scripts, Collada Three.js viewer,
 * lazy media pausing, and the Navigation HUD / Graph Overview canvas.
 */
(function (document, window) {
  "use strict";

  var graphData = null;
  var impressApi = null;
  var graphvizPromise = null;
  var colladaControllers = new WeakMap();
  var mermaidRenderCounter = 0;

  function decodeB64Utf8(b64) {
    var binary = atob((b64 || "").replace(/\s+/g, ""));
    var bytes = new Uint8Array(binary.length);
    for (var i = 0; i < binary.length; i++) {
      bytes[i] = binary.charCodeAt(i);
    }
    return new TextDecoder("utf-8").decode(bytes);
  }

  function loadGraphData() {
    if (window.__IMPRESS_AGAIN_GRAPH__) {
      graphData = window.__IMPRESS_AGAIN_GRAPH__;
      return graphData;
    }
    var el = document.getElementById("ia-nav-graph");
    if (el && el.textContent) {
      try {
        graphData = JSON.parse(el.textContent);
        window.__IMPRESS_AGAIN_GRAPH__ = graphData;
      } catch (_err) {
        graphData = { nodes: [], edges: [], masking: { mode: "all", hops: 2 } };
      }
    }
    return graphData;
  }

  // ---------- PlantUML 6-bit encoder ----------
  function encodePlantUml6bit(b) {
    if (b < 10) return String.fromCharCode(48 + b);
    b -= 10;
    if (b < 26) return String.fromCharCode(65 + b);
    b -= 26;
    if (b < 26) return String.fromCharCode(97 + b);
    b -= 26;
    if (b === 0) return "-";
    if (b === 1) return "_";
    return "?";
  }

  function append3bytes(b1, b2, b3) {
    var c1 = b1 >> 2;
    var c2 = ((b1 & 0x3) << 4) | (b2 >> 4);
    var c3 = ((b2 & 0xf) << 2) | (b3 >> 6);
    var c4 = b3 & 0x3f;
    return (
      encodePlantUml6bit(c1 & 0x3f) +
      encodePlantUml6bit(c2 & 0x3f) +
      encodePlantUml6bit(c3 & 0x3f) +
      encodePlantUml6bit(c4 & 0x3f)
    );
  }

  function encodePlantUml(text) {
    if (!window.pako || !window.pako.deflateRaw) {
      return null;
    }
    var utf8 = new TextEncoder().encode(text);
    var deflated = window.pako.deflateRaw(utf8, { level: 9 });
    var out = "";
    for (var i = 0; i < deflated.length; i += 3) {
      if (i + 2 === deflated.length) {
        out += append3bytes(deflated[i], deflated[i + 1], 0);
      } else if (i + 1 === deflated.length) {
        out += append3bytes(deflated[i], 0, 0);
      } else {
        out += append3bytes(deflated[i], deflated[i + 1], deflated[i + 2]);
      }
    }
    return out;
  }

  function renderPlantUmlInScope(scope) {
    var server = (graphData && graphData.plantumlServer) || "https://www.plantuml.com/plantuml/svg";
    var nodes = scope.querySelectorAll(".ia-plantuml[data-source-b64]:not([data-ia-rendered])");
    nodes.forEach(function (el) {
      el.dataset.iaRendered = "1";
      var source = decodeB64Utf8(el.dataset.sourceB64);
      var encoded = encodePlantUml(source);
      if (!encoded) {
        el.innerHTML = "<pre>" + escapeHtml(source) + "</pre>";
        return;
      }
      var url = server.replace(/\/+$/, "") + "/" + encoded;
      var img = document.createElement("img");
      img.alt = "PlantUML Diagram";
      img.src = url;
      img.onerror = function () {
        el.innerHTML =
          '<div class="ia-diagram-status">PlantUML server unreachable (' +
          escapeHtml(server) +
          ") — showing source:</div><pre>" +
          escapeHtml(source) +
          "</pre>";
      };
      el.innerHTML = "";
      el.appendChild(img);
    });
  }

  // ---------- Graphviz WASM renderer ----------
  function getGraphviz() {
    if (!graphvizPromise && window.ImpressGraphviz && typeof window.ImpressGraphviz.load === "function") {
      graphvizPromise = window.ImpressGraphviz.load();
    }
    return graphvizPromise;
  }

  function renderGraphvizInScope(scope) {
    var nodes = scope.querySelectorAll(".ia-graphviz[data-source-b64]:not([data-ia-rendered])");
    if (!nodes.length) return;
    var gvPromise = getGraphviz();
    nodes.forEach(function (el) {
      el.dataset.iaRendered = "1";
      var dotSource = decodeB64Utf8(el.dataset.sourceB64);
      if (!gvPromise) {
        el.innerHTML = "<pre>" + escapeHtml(dotSource) + "</pre>";
        return;
      }
      gvPromise
        .then(function (gv) {
          var svg = gv.dot(dotSource);
          el.innerHTML = svg;
        })
        .catch(function (err) {
          el.innerHTML =
            '<div class="ia-diagram-status">Graphviz render error: ' +
            escapeHtml(String(err)) +
            "</div><pre>" +
            escapeHtml(dotSource) +
            "</pre>";
        });
    });
  }

  // ---------- Mermaid renderer ----------
  var mermaidInitialized = false;
  function renderMermaidInScope(scope) {
    if (!window.mermaid) return;
    if (!mermaidInitialized) {
      mermaidInitialized = true;
      window.mermaid.initialize({
        startOnLoad: false,
        securityLevel: "loose",
        theme: (graphData && graphData.mermaidTheme) || "dark",
      });
    }
    var nodes = scope.querySelectorAll(".ia-mermaid[data-source-b64]:not([data-ia-rendered])");
    nodes.forEach(function (el) {
      el.dataset.iaRendered = "1";
      var src = decodeB64Utf8(el.dataset.sourceB64);
      var renderId = "ia-mmd-svg-" + ++mermaidRenderCounter;
      window.mermaid
        .render(renderId, src)
        .then(function (res) {
          el.innerHTML = res.svg;
        })
        .catch(function (err) {
          el.innerHTML =
            '<div class="ia-diagram-status">Mermaid render error: ' +
            escapeHtml(String(err)) +
            "</div><pre>" +
            escapeHtml(src) +
            "</pre>";
        });
    });
  }

  // ---------- Dynamic CSV Table (paging, filtering, sorting) ----------
  function renderCsvTablesInScope(scope) {
    var tables = scope.querySelectorAll(".ia-csv-table[data-config-b64]:not([data-ia-rendered])");
    tables.forEach(function (container) {
      container.dataset.iaRendered = "1";
      var cfg = JSON.parse(decodeB64Utf8(container.dataset.configB64));
      var state = {
        query: "",
        sortCol: -1,
        sortAsc: true,
        page: 1,
        pageSize: Math.max(1, cfg.pageSize || 5),
      };

      function getFilteredSorted() {
        var rows = (cfg.rows || []).slice();
        if (state.query) {
          var q = state.query.toLowerCase();
          rows = rows.filter(function (row) {
            return row.some(function (cell) {
              return String(cell).toLowerCase().indexOf(q) !== -1;
            });
          });
        }
        if (state.sortCol >= 0) {
          var col = state.sortCol;
          var dir = state.sortAsc ? 1 : -1;
          rows.sort(function (a, b) {
            var va = a[col] !== undefined ? a[col] : "";
            var vb = b[col] !== undefined ? b[col] : "";
            var na = Number(va);
            var nb = Number(vb);
            if (va !== "" && vb !== "" && !isNaN(na) && !isNaN(nb)) {
              return (na - nb) * dir;
            }
            return String(va).localeCompare(String(vb)) * dir;
          });
        }
        return rows;
      }

      container.innerHTML = "";
      var toolbar = document.createElement("div");
      toolbar.className = "ia-table-toolbar";
      var titleEl = document.createElement("span");
      titleEl.className = "ia-table-title";
      titleEl.textContent = cfg.title || "";
      toolbar.appendChild(titleEl);

      if (cfg.filterable !== false) {
        var input = document.createElement("input");
        input.type = "search";
        input.className = "ia-table-filter";
        input.placeholder = "Filter rows…";
        input.addEventListener("input", function () {
          state.query = input.value.trim();
          state.page = 1;
          drawBody();
        });
        // Prevent impress.js keyboard shortcuts while typing in search input
        input.addEventListener("keydown", function (e) { e.stopPropagation(); });
        toolbar.appendChild(input);
      }
      container.appendChild(toolbar);

      var scrollWrap = document.createElement("div");
      scrollWrap.className = "ia-table-scroll";
      var tableEl = document.createElement("table");
      var thead = document.createElement("thead");
      var headerRow = document.createElement("tr");
      (cfg.headers || []).forEach(function (h, idx) {
        var th = document.createElement("th");
        th.textContent = h;
        if (cfg.sortable !== false) {
          th.className = "ia-sortable";
          th.addEventListener("click", function () {
            if (state.sortCol === idx) {
              state.sortAsc = !state.sortAsc;
            } else {
              state.sortCol = idx;
              state.sortAsc = true;
            }
            updateHeaderIndicators();
            drawBody();
          });
        }
        headerRow.appendChild(th);
      });
      thead.appendChild(headerRow);
      tableEl.appendChild(thead);
      var tbody = document.createElement("tbody");
      tableEl.appendChild(tbody);
      scrollWrap.appendChild(tableEl);
      container.appendChild(scrollWrap);

      var pager = document.createElement("div");
      pager.className = "ia-table-pager";
      var info = document.createElement("span");
      var btnGroup = document.createElement("span");
      var prevBtn = document.createElement("button");
      prevBtn.type = "button";
      prevBtn.textContent = "Prev";
      var nextBtn = document.createElement("button");
      nextBtn.type = "button";
      nextBtn.textContent = "Next";
      prevBtn.addEventListener("click", function () {
        if (state.page > 1) {
          state.page--;
          drawBody();
        }
      });
      nextBtn.addEventListener("click", function () {
        state.page++;
        drawBody();
      });
      btnGroup.appendChild(prevBtn);
      btnGroup.appendChild(nextBtn);
      pager.appendChild(info);
      pager.appendChild(btnGroup);
      container.appendChild(pager);

      function updateHeaderIndicators() {
        var ths = headerRow.querySelectorAll("th");
        ths.forEach(function (th, idx) {
          var base = cfg.headers[idx];
          if (state.sortCol === idx) {
            th.textContent = base + (state.sortAsc ? " ▲" : " ▼");
          } else {
            th.textContent = base;
          }
        });
      }

      function drawBody() {
        var allRows = getFilteredSorted();
        var totalPages = Math.max(1, Math.ceil(allRows.length / state.pageSize));
        if (state.page > totalPages) state.page = totalPages;
        var start = (state.page - 1) * state.pageSize;
        var pageRows = allRows.slice(start, start + state.pageSize);

        tbody.innerHTML = "";
        pageRows.forEach(function (row) {
          var tr = document.createElement("tr");
          (cfg.headers || []).forEach(function (_h, idx) {
            var td = document.createElement("td");
            td.textContent = row[idx] !== undefined ? row[idx] : "";
            tr.appendChild(td);
          });
          tbody.appendChild(tr);
        });

        info.textContent =
          "Showing " + pageRows.length + " of " + allRows.length + " row(s) · Page " + state.page + "/" + totalPages;
        prevBtn.disabled = state.page <= 1;
        nextBtn.disabled = state.page >= totalPages;
      }

      drawBody();
    });
  }

  // ---------- D3.js Charts & Custom Scripts ----------
  function renderD3InScope(scope) {
    if (!window.d3) return;
    var d3 = window.d3;

    // Pre-configured bar & line charts
    scope.querySelectorAll(".ia-d3-chart[data-config-b64]:not([data-ia-rendered])").forEach(function (el) {
      el.dataset.iaRendered = "1";
      var cfg = JSON.parse(decodeB64Utf8(el.dataset.configB64));
      var data = cfg.data || [];
      var width = Math.max(460, el.clientWidth - 28 || 680);
      var height = cfg.height || 320;
      var margin = { top: cfg.title ? 38 : 20, right: 24, bottom: 52, left: 56 };
      var innerW = width - margin.left - margin.right;
      var innerH = height - margin.top - margin.bottom;

      el.innerHTML = "";
      var svg = d3
        .select(el)
        .append("svg")
        .attr("viewBox", "0 0 " + width + " " + height)
        .attr("width", "100%")
        .attr("height", height);

      if (cfg.title) {
        svg
          .append("text")
          .attr("x", width / 2)
          .attr("y", 22)
          .attr("text-anchor", "middle")
          .attr("fill", "#e2e8f0")
          .attr("font-size", "15px")
          .attr("font-weight", "700")
          .text(cfg.title);
      }

      var g = svg.append("g").attr("transform", "translate(" + margin.left + "," + margin.top + ")");
      var maxVal = d3.max(data, function (d) { return d.value; }) || 1;
      var y = d3.scaleLinear().domain([0, maxVal * 1.12]).nice().range([innerH, 0]);

      if (cfg.chartType === "bar") {
        var xBar = d3
          .scaleBand()
          .domain(data.map(function (d) { return d.label; }))
          .range([0, innerW])
          .padding(0.24);

        g.append("g")
          .attr("transform", "translate(0," + innerH + ")")
          .call(d3.axisBottom(xBar))
          .selectAll("text")
          .attr("fill", "#cbd5e1");

        g.append("g").call(d3.axisLeft(y).ticks(5)).selectAll("text").attr("fill", "#cbd5e1");
        g.selectAll(".domain, .tick line").attr("stroke", "rgba(148,163,184,0.35)");

        g.selectAll("rect")
          .data(data)
          .enter()
          .append("rect")
          .attr("x", function (d) { return xBar(d.label); })
          .attr("y", function (d) { return y(d.value); })
          .attr("width", xBar.bandwidth())
          .attr("height", function (d) { return Math.max(0, innerH - y(d.value)); })
          .attr("rx", 5)
          .attr("fill", cfg.color || "#38bdf8");

        g.selectAll(".ia-bar-val")
          .data(data)
          .enter()
          .append("text")
          .attr("class", "ia-bar-val")
          .attr("x", function (d) { return xBar(d.label) + xBar.bandwidth() / 2; })
          .attr("y", function (d) { return y(d.value) - 6; })
          .attr("text-anchor", "middle")
          .attr("fill", "#e2e8f0")
          .attr("font-size", "12px")
          .text(function (d) { return d.value; });
      } else {
        var xLine = d3
          .scalePoint()
          .domain(data.map(function (d) { return d.label; }))
          .range([0, innerW])
          .padding(0.2);

        g.append("g")
          .attr("transform", "translate(0," + innerH + ")")
          .call(d3.axisBottom(xLine))
          .selectAll("text")
          .attr("fill", "#cbd5e1");

        g.append("g").call(d3.axisLeft(y).ticks(5)).selectAll("text").attr("fill", "#cbd5e1");
        g.selectAll(".domain, .tick line").attr("stroke", "rgba(148,163,184,0.35)");

        var lineGen = d3
          .line()
          .x(function (d) { return xLine(d.label); })
          .y(function (d) { return y(d.value); })
          .curve(d3.curveMonotoneX);

        g.append("path")
          .datum(data)
          .attr("fill", "none")
          .attr("stroke", cfg.color || "#34d399")
          .attr("stroke-width", 3)
          .attr("d", lineGen);

        g.selectAll("circle")
          .data(data)
          .enter()
          .append("circle")
          .attr("cx", function (d) { return xLine(d.label); })
          .attr("cy", function (d) { return y(d.value); })
          .attr("r", 5)
          .attr("fill", cfg.color || "#34d399")
          .attr("stroke", "#0f172a")
          .attr("stroke-width", 2);
      }
    });

    // Word cloud from YAML
    scope.querySelectorAll(".ia-d3-wordcloud[data-config-b64]:not([data-ia-rendered])").forEach(function (el) {
      el.dataset.iaRendered = "1";
      var cfg = JSON.parse(decodeB64Utf8(el.dataset.configB64));
      var w = cfg.width || 680;
      var h = cfg.height || 340;
      var words = (cfg.words || []).map(function (item) {
        return { text: item.text, size: Math.max(12, Math.min(64, Number(item.size) || 20)) };
      });
      var palette = ["#38bdf8", "#818cf8", "#34d399", "#f472b6", "#fbbf24", "#a78bfa", "#22d3ee"];

      el.innerHTML = "";
      if (d3.layout && typeof d3.layout.cloud === "function") {
        d3.layout
          .cloud()
          .size([w, h])
          .words(words)
          .padding(6)
          .rotate(function (_d, i) { return (i % 4 === 0 ? -25 : 0); })
          .font("sans-serif")
          .fontSize(function (d) { return d.size; })
          .on("end", function (placed) {
            var svg = d3
              .select(el)
              .append("svg")
              .attr("viewBox", "0 0 " + w + " " + h)
              .attr("width", "100%")
              .attr("height", h);
            if (cfg.title) {
              svg
                .append("text")
                .attr("x", w / 2)
                .attr("y", 20)
                .attr("text-anchor", "middle")
                .attr("fill", "#e2e8f0")
                .attr("font-size", "15px")
                .attr("font-weight", "700")
                .text(cfg.title);
            }
            svg
              .append("g")
              .attr("transform", "translate(" + w / 2 + "," + (h / 2 + 10) + ")")
              .selectAll("text")
              .data(placed)
              .enter()
              .append("text")
              .style("font-size", function (d) { return d.size + "px"; })
              .style("font-weight", "700")
              .style("fill", function (_d, i) { return palette[i % palette.length]; })
              .attr("text-anchor", "middle")
              .attr("transform", function (d) {
                return "translate(" + [d.x, d.y] + ")rotate(" + d.rotate + ")";
              })
              .text(function (d) { return d.text; });
          })
          .start();
      } else {
        // Simple graceful fallback if d3-cloud unavailable
        el.innerHTML = words.map(function (wd) { return "<span>" + escapeHtml(wd.text) + "</span> "; }).join("");
      }
    });

    // Custom D3 scripts
    scope.querySelectorAll(".ia-d3-custom[data-script-b64]:not([data-ia-rendered])").forEach(function (el) {
      el.dataset.iaRendered = "1";
      var script = decodeB64Utf8(el.dataset.scriptB64);
      var width = Math.max(460, el.clientWidth - 24 || 680);
      var height = 320;
      try {
        var fn = new Function("container", "d3", "width", "height", script);
        fn(el, d3, width, height);
      } catch (err) {
        el.innerHTML = '<div class="ia-diagram-status">D3 script error: ' + escapeHtml(String(err)) + "</div>";
      }
    });
  }

  // ---------- Collada 3D Three.js viewer (lazy mount + pause on mask/leave) ----------
  function initColladaViewer(el) {
    if (!window.THREE || !window.THREE.ColladaLoader) {
      el.innerHTML = '<div class="ia-diagram-status">Three.js ColladaLoader not loaded.</div>';
      return null;
    }
    var THREE = window.THREE;
    var width = el.clientWidth || 900;
    var height = el.clientHeight || 520;

    var scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0b1224);

    var camera = new THREE.PerspectiveCamera(45, width / height, 0.05, 2000);
    camera.position.set(4, 3, 5);

    var renderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
    } catch (err) {
      el.innerHTML = '<div class="ia-diagram-status">WebGL unavailable: ' + escapeHtml(String(err)) + "</div>";
      return null;
    }
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    el.innerHTML = "";
    el.appendChild(renderer.domElement);

    // Prevent impress.js from hijacking drag/wheel gestures on 3D canvas
    ["pointerdown", "mousedown", "wheel", "touchstart"].forEach(function (evName) {
      renderer.domElement.addEventListener(evName, function (e) { e.stopPropagation(); });
    });

    var ambient = new THREE.AmbientLight(0xffffff, 0.85);
    scene.add(ambient);
    var dirLight = new THREE.DirectionalLight(0xbae6fd, 1.4);
    dirLight.position.set(8, 12, 10);
    scene.add(dirLight);
    var fillLight = new THREE.DirectionalLight(0x818cf8, 0.7);
    fillLight.position.set(-8, -4, -6);
    scene.add(fillLight);

    var grid = new THREE.GridHelper(10, 10, 0x38bdf8, 0x1e293b);
    scene.add(grid);

    var controls = new THREE.OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;

    var daeText = decodeB64Utf8(el.dataset.colladaB64);
    var loader = new THREE.ColladaLoader();
    var rootModel = null;
    try {
      var collada = loader.parse(daeText, "");
      rootModel = collada.scene;
      // Normalize scale & center at origin
      var box = new THREE.Box3().setFromObject(rootModel);
      var size = new THREE.Vector3();
      var center = new THREE.Vector3();
      box.getSize(size);
      box.getCenter(center);
      var maxDim = Math.max(size.x, size.y, size.z) || 1;
      var targetScale = 3.2 / maxDim;
      rootModel.scale.multiplyScalar(targetScale);
      rootModel.position.sub(center.multiplyScalar(targetScale));
      scene.add(rootModel);
    } catch (err) {
      el.innerHTML = '<div class="ia-diagram-status">Collada parse error: ' + escapeHtml(String(err)) + "</div>";
      return null;
    }

    var rafId = null;
    var running = false;

    function animate() {
      if (!running) return;
      rafId = window.requestAnimationFrame(animate);
      if (rootModel) {
        rootModel.rotation.y += 0.004;
      }
      controls.update();
      renderer.render(scene, camera);
    }

    var ctrl = {
      start: function () {
        if (!running) {
          running = true;
          animate();
        }
      },
      pause: function () {
        running = false;
        if (rafId !== null) {
          window.cancelAnimationFrame(rafId);
          rafId = null;
        }
      },
    };
    colladaControllers.set(el, ctrl);
    return ctrl;
  }

  function activateColladaInStep(stepEl) {
    stepEl.querySelectorAll(".ia-collada-viewer").forEach(function (el) {
      var ctrl = colladaControllers.get(el) || initColladaViewer(el);
      if (ctrl) ctrl.start();
    });
  }

  function pauseMediaInStep(stepEl) {
    stepEl.querySelectorAll(".ia-collada-viewer").forEach(function (el) {
      var ctrl = colladaControllers.get(el);
      if (ctrl) ctrl.pause();
    });
    stepEl.querySelectorAll("video[data-ia-lazy-video]").forEach(function (vid) {
      try {
        vid.pause();
      } catch (_err) {}
    });
  }

  // ---------- Offline KaTeX Math renderer ----------
  function renderMathInScope(scope) {
    if (!window.katex || typeof window.katex.render !== "function") return;
    scope.querySelectorAll(".ia-math[data-math-b64]:not([data-ia-rendered])").forEach(function (el) {
      el.dataset.iaRendered = "1";
      var expr = decodeB64Utf8(el.dataset.mathB64);
      var displayMode = el.classList.contains("ia-math-display");
      try {
        window.katex.render(expr, el, { displayMode: displayMode, throwOnError: false });
      } catch (_err) {
        el.textContent = expr;
      }
    });
  }

  // ---------- Autonomous Embedded HTML5 Video Player ----------
  function formatVideoTime(sec) {
    if (!isFinite(sec) || sec < 0) return "0:00";
    var total = Math.floor(sec);
    var m = Math.floor(total / 60);
    var s = total % 60;
    return m + ":" + (s < 10 ? "0" + s : String(s));
  }

  function initVideoPlayersInScope(scope) {
    scope.querySelectorAll(".ia-video-player[data-ia-custom-player='true']:not([data-ia-vp-init])").forEach(function (shell) {
      shell.dataset.iaVpInit = "1";
      var video = shell.querySelector("video");
      if (!video) return;

      var bar = document.createElement("div");
      bar.className = "ia-vp-controls";

      var playBtn = document.createElement("button");
      playBtn.type = "button";
      playBtn.className = "ia-vp-btn ia-vp-play";
      playBtn.textContent = "▶";
      playBtn.title = "Play / Pause";

      var seek = document.createElement("input");
      seek.type = "range";
      seek.className = "ia-vp-seek";
      seek.min = "0";
      seek.max = "1000";
      seek.value = "0";
      seek.setAttribute("aria-label", "Seek video");

      var timeEl = document.createElement("span");
      timeEl.className = "ia-vp-time";
      timeEl.textContent = "0:00 / 0:00";

      var muteBtn = document.createElement("button");
      muteBtn.type = "button";
      muteBtn.className = "ia-vp-btn ia-vp-mute";
      muteBtn.textContent = video.muted ? "🔇" : "🔊";
      muteBtn.title = "Mute / Unmute";

      var speeds = [0.5, 1, 1.25, 1.5, 2];
      var speedIdx = 1;
      var initRate = parseFloat(video.dataset.iaRate || "1");
      if (isFinite(initRate) && initRate > 0) {
        video.playbackRate = initRate;
        var foundIdx = speeds.indexOf(initRate);
        if (foundIdx >= 0) speedIdx = foundIdx;
      }
      var speedBtn = document.createElement("button");
      speedBtn.type = "button";
      speedBtn.className = "ia-vp-btn ia-vp-speed";
      speedBtn.textContent = (video.playbackRate || 1) + "x";
      speedBtn.title = "Playback speed";

      var fsBtn = document.createElement("button");
      fsBtn.type = "button";
      fsBtn.className = "ia-vp-btn ia-vp-fs";
      fsBtn.textContent = "⛶";
      fsBtn.title = "Fullscreen";

      bar.appendChild(playBtn);
      bar.appendChild(seek);
      bar.appendChild(timeEl);
      bar.appendChild(muteBtn);
      bar.appendChild(speedBtn);
      bar.appendChild(fsBtn);
      shell.appendChild(bar);

      function stopKey(ev) { ev.stopPropagation(); }
      bar.addEventListener("keydown", stopKey);
      bar.addEventListener("click", function (ev) { ev.stopPropagation(); });

      function syncUi() {
        playBtn.textContent = video.paused ? "▶" : "⏸";
        muteBtn.textContent = video.muted || video.volume === 0 ? "🔇" : "🔊";
        var dur = isFinite(video.duration) && video.duration > 0 ? video.duration : 0;
        var cur = isFinite(video.currentTime) ? video.currentTime : 0;
        timeEl.textContent = formatVideoTime(cur) + " / " + formatVideoTime(dur);
        if (dur > 0) {
          seek.value = String(Math.round((cur / dur) * 1000));
        }
      }

      function togglePlay(ev) {
        if (ev && typeof ev.stopPropagation === "function") ev.stopPropagation();
        if (video.paused) {
          var p = video.play();
          if (p && typeof p.catch === "function") {
            p.catch(function () {
              video.muted = true;
              var p2 = video.play();
              if (p2 && typeof p2.catch === "function") p2.catch(function () {});
            });
          }
        } else {
          video.pause();
        }
      }

      playBtn.addEventListener("click", togglePlay);
      video.addEventListener("click", togglePlay);
      muteBtn.addEventListener("click", function () {
        video.muted = !video.muted;
        syncUi();
      });
      speedBtn.addEventListener("click", function () {
        speedIdx = (speedIdx + 1) % speeds.length;
        video.playbackRate = speeds[speedIdx];
        speedBtn.textContent = speeds[speedIdx] + "x";
      });
      fsBtn.addEventListener("click", function () {
        if (document.fullscreenElement) {
          document.exitFullscreen().catch(function () {});
        } else if (shell.requestFullscreen) {
          shell.requestFullscreen().catch(function () {});
        }
      });
      seek.addEventListener("input", function () {
        if (isFinite(video.duration) && video.duration > 0) {
          video.currentTime = (Number(seek.value) / 1000) * video.duration;
        }
      });

      var startSec = parseFloat(video.dataset.iaStart || "");
      var endSec = parseFloat(video.dataset.iaEnd || "");
      function applyInitialMeta() {
        if (isFinite(startSec) && startSec > 0 && video.currentTime < startSec) {
          try { video.currentTime = startSec; } catch (_err) {}
        }
        syncUi();
      }
      video.addEventListener("loadedmetadata", applyInitialMeta);
      video.addEventListener("durationchange", syncUi);
      video.addEventListener("canplay", syncUi);
      video.addEventListener("error", function () {
        timeEl.textContent = "Video load error";
      });
      if (video.readyState >= 1) {
        applyInitialMeta();
      }
      video.addEventListener("timeupdate", function () {
        if (isFinite(endSec) && endSec > 0 && video.currentTime >= endSec) {
          if (video.loop) {
            video.currentTime = isFinite(startSec) ? startSec : 0;
          } else {
            video.pause();
          }
        }
        syncUi();
      });
      video.addEventListener("play", syncUi);
      video.addEventListener("pause", syncUi);
      video.addEventListener("volumechange", syncUi);
      syncUi();
    });
  }

  function activateVideosInStep(stepEl) {
    initVideoPlayersInScope(stepEl);
    stepEl.querySelectorAll("video[data-ia-lazy-video]").forEach(function (vid) {
      var rate = parseFloat(vid.dataset.iaRate || "");
      if (isFinite(rate) && rate > 0) {
        vid.playbackRate = rate;
      }
      if (vid.dataset.iaAutoplay === "true") {
        var startSec = parseFloat(vid.dataset.iaStart || "");
        if (isFinite(startSec) && startSec >= 0) {
          try { vid.currentTime = startSec; } catch (_err) {}
        }
        var p = vid.play();
        if (p && typeof p.catch === "function") {
          p.catch(function () {
            // Browser autoplay policy fallback: retry muted
            vid.muted = true;
            var p2 = vid.play();
            if (p2 && typeof p2.catch === "function") p2.catch(function () {});
          });
        }
      }
    });
  }

  // ---------- Unified Slide Stepping (Fragments, Stepped Code, SVG Focus, WAAPI Timelines) ----------
  var stepClickCounters = new WeakMap();

  var WAAPI_PRESETS = {
    "fade-in": [{ opacity: 0 }, { opacity: 1 }],
    "fade-up": [
      { opacity: 0, transform: "translateY(22px)" },
      { opacity: 1, transform: "translateY(0)" },
    ],
    "slide-left": [
      { opacity: 0, transform: "translateX(36px)" },
      { opacity: 1, transform: "translateX(0)" },
    ],
    "slide-right": [
      { opacity: 0, transform: "translateX(-36px)" },
      { opacity: 1, transform: "translateX(0)" },
    ],
    "zoom-in": [
      { opacity: 0, transform: "scale(0.84)" },
      { opacity: 1, transform: "scale(1)" },
    ],
    pulse: [
      { transform: "scale(1)" },
      { transform: "scale(1.06)" },
      { transform: "scale(1)" },
    ],
    shake: [
      { transform: "translateX(0)" },
      { transform: "translateX(-8px)" },
      { transform: "translateX(8px)" },
      { transform: "translateX(-4px)" },
      { transform: "translateX(0)" },
    ],
  };

  function runWaapiTimelines(stepEl, triggerName) {
    if (!stepEl) return;
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }
    stepEl.querySelectorAll(".ia-timeline[data-timeline-b64]").forEach(function (node) {
      var entries = [];
      try {
        entries = JSON.parse(decodeB64Utf8(node.dataset.timelineB64));
      } catch (_err) {
        return;
      }
      entries.forEach(function (item) {
        if (!item || String(item.on || "enter").toLowerCase() !== triggerName) return;
        var selector = item.target;
        if (!selector) return;
        var targets = stepEl.querySelectorAll(selector);
        var frames = Array.isArray(item.keyframes)
          ? item.keyframes
          : WAAPI_PRESETS[String(item.effect || "fade-up").toLowerCase()] || WAAPI_PRESETS["fade-up"];
        var opts = {
          duration: Number(item.duration || 500),
          delay: Number(item.delay || 0),
          easing: String(item.easing || "ease-out"),
          fill: "both",
        };
        targets.forEach(function (el) {
          if (typeof el.animate === "function") {
            el.animate(frames, opts);
          }
        });
      });
    });
  }

  function applyCodeStepHighlight(blockEl, stepIdx) {
    var groups = [];
    try {
      groups = JSON.parse(blockEl.dataset.iaCodeSteps || "[]");
    } catch (_err) {
      return;
    }
    if (!groups.length) return;
    var clamped = Math.max(0, Math.min(stepIdx, groups.length - 1));
    blockEl.dataset.iaCodeStepIdx = String(clamped);
    var activeLines = groups[clamped] || [];
    var activeSet = {};
    activeLines.forEach(function (ln) { activeSet[String(ln)] = true; });
    var hasFocus = activeLines.length > 0;
    blockEl.classList.toggle("ia-code-focused", hasFocus);

    var lineSpans = blockEl.querySelectorAll('span[id^="ia-cl-"]');
    lineSpans.forEach(function (sp, idx) {
      var lineNo = String(idx + 1);
      sp.classList.toggle("hll", Boolean(activeSet[lineNo]));
    });
  }

  function applySvgStepFocus(wrapEl, stepIdx) {
    var steps = [];
    try {
      steps = JSON.parse(wrapEl.dataset.iaSvgSteps || "[]");
    } catch (_err) {
      return;
    }
    var svg = wrapEl.querySelector("svg");
    if (!svg || !steps.length) return;
    wrapEl.dataset.iaSvgStepIdx = String(stepIdx);
    var allShapes = svg.querySelectorAll("g, path, rect, circle, ellipse, polygon, line, text");
    allShapes.forEach(function (el) {
      el.classList.remove("ia-svg-dim", "ia-svg-focus");
    });
    if (stepIdx < 0 || stepIdx >= steps.length) return;
    var sel = String(steps[stepIdx] || "").trim();
    if (!sel || sel.toLowerCase() === "all") return;

    allShapes.forEach(function (el) { el.classList.add("ia-svg-dim"); });
    try {
      svg.querySelectorAll(sel).forEach(function (el) {
        el.classList.remove("ia-svg-dim");
        el.classList.add("ia-svg-focus");
        el.querySelectorAll("*").forEach(function (child) {
          child.classList.remove("ia-svg-dim");
          child.classList.add("ia-svg-focus");
        });
      });
    } catch (_err) {}
  }

  function getOrderedFragmentGroups(stepEl) {
    if (!stepEl) return [];
    var list = Array.prototype.slice.call(stepEl.querySelectorAll(".fragment"));
    var groupsMap = {};
    var orderKeys = [];
    var autoKey = 10000;
    list.forEach(function (el) {
      var idxAttr = el.getAttribute("data-step") || el.getAttribute("data-fragment-index");
      var key = idxAttr !== null && !isNaN(Number(idxAttr)) ? Number(idxAttr) : autoKey++;
      if (!groupsMap[key]) {
        groupsMap[key] = [];
        orderKeys.push(key);
      }
      groupsMap[key].push(el);
    });
    orderKeys.sort(function (a, b) { return a - b; });
    return orderKeys.map(function (k) { return groupsMap[k]; });
  }

  function hasPendingSlideSteps(stepEl) {
    if (!stepEl) return false;
    var groups = getOrderedFragmentGroups(stepEl);
    if (groups.some(function (grp) { return grp.some(function (f) { return !f.classList.contains("ia-visible"); }); })) {
      return true;
    }
    var codeBlocks = stepEl.querySelectorAll(".ia-code-block[data-ia-code-steps]");
    for (var i = 0; i < codeBlocks.length; i++) {
      var cSteps = JSON.parse(codeBlocks[i].dataset.iaCodeSteps || "[]");
      var cIdx = Number(codeBlocks[i].dataset.iaCodeStepIdx || "0");
      if (cIdx + 1 < cSteps.length) return true;
    }
    var svgWraps = stepEl.querySelectorAll(".ia-svg-steps[data-ia-svg-steps]");
    for (var j = 0; j < svgWraps.length; j++) {
      var sSteps = JSON.parse(svgWraps[j].dataset.iaSvgSteps || "[]");
      var sIdx = Number(svgWraps[j].dataset.iaSvgStepIdx || "-1");
      if (sIdx + 1 < sSteps.length) return true;
    }
    return false;
  }

  function hasRevealedSlideSteps(stepEl) {
    if (!stepEl) return false;
    var groups = getOrderedFragmentGroups(stepEl);
    if (groups.some(function (grp) { return grp.some(function (f) { return f.classList.contains("ia-visible"); }); })) {
      return true;
    }
    var codeBlocks = stepEl.querySelectorAll(".ia-code-block[data-ia-code-steps]");
    for (var i = 0; i < codeBlocks.length; i++) {
      if (Number(codeBlocks[i].dataset.iaCodeStepIdx || "0") > 0) return true;
    }
    var svgWraps = stepEl.querySelectorAll(".ia-svg-steps[data-ia-svg-steps]");
    for (var j = 0; j < svgWraps.length; j++) {
      if (Number(svgWraps[j].dataset.iaSvgStepIdx || "-1") >= 0) return true;
    }
    return false;
  }

  function advanceFragmentOrNext() {
    var active = document.querySelector("#impress .step.active");
    if (active) {
      var nextClick = (stepClickCounters.get(active) || 0) + 1;
      // 1. Reveal next fragment group
      var groups = getOrderedFragmentGroups(active);
      for (var i = 0; i < groups.length; i++) {
        if (groups[i].some(function (f) { return !f.classList.contains("ia-visible"); })) {
          groups[i].forEach(function (f) { f.classList.add("ia-visible"); });
          stepClickCounters.set(active, nextClick);
          runWaapiTimelines(active, "click:" + nextClick);
          return true;
        }
      }
      // 2. Advance stepped code highlighting
      var codeBlocks = active.querySelectorAll(".ia-code-block[data-ia-code-steps]");
      for (var c = 0; c < codeBlocks.length; c++) {
        var cSteps = JSON.parse(codeBlocks[c].dataset.iaCodeSteps || "[]");
        var cIdx = Number(codeBlocks[c].dataset.iaCodeStepIdx || "0");
        if (cIdx + 1 < cSteps.length) {
          applyCodeStepHighlight(codeBlocks[c], cIdx + 1);
          stepClickCounters.set(active, nextClick);
          runWaapiTimelines(active, "click:" + nextClick);
          return true;
        }
      }
      // 3. Advance stepped SVG focus
      var svgWraps = active.querySelectorAll(".ia-svg-steps[data-ia-svg-steps]");
      for (var s = 0; s < svgWraps.length; s++) {
        var sSteps = JSON.parse(svgWraps[s].dataset.iaSvgSteps || "[]");
        var sIdx = Number(svgWraps[s].dataset.iaSvgStepIdx || "-1");
        if (sIdx + 1 < sSteps.length) {
          applySvgStepFocus(svgWraps[s], sIdx + 1);
          stepClickCounters.set(active, nextClick);
          runWaapiTimelines(active, "click:" + nextClick);
          return true;
        }
      }
    }
    if (impressApi) impressApi.next();
    return false;
  }

  function retreatFragmentOrPrev() {
    var active = document.querySelector("#impress .step.active");
    if (active) {
      var curClick = stepClickCounters.get(active) || 0;
      // Reverse order: SVG steps -> code steps -> fragments
      var svgWraps = active.querySelectorAll(".ia-svg-steps[data-ia-svg-steps]");
      for (var s = svgWraps.length - 1; s >= 0; s--) {
        var sIdx = Number(svgWraps[s].dataset.iaSvgStepIdx || "-1");
        if (sIdx >= 0) {
          applySvgStepFocus(svgWraps[s], sIdx - 1);
          stepClickCounters.set(active, Math.max(0, curClick - 1));
          return true;
        }
      }
      var codeBlocks = active.querySelectorAll(".ia-code-block[data-ia-code-steps]");
      for (var c = codeBlocks.length - 1; c >= 0; c--) {
        var cIdx = Number(codeBlocks[c].dataset.iaCodeStepIdx || "0");
        if (cIdx > 0) {
          applyCodeStepHighlight(codeBlocks[c], cIdx - 1);
          stepClickCounters.set(active, Math.max(0, curClick - 1));
          return true;
        }
      }
      var groups = getOrderedFragmentGroups(active);
      for (var i = groups.length - 1; i >= 0; i--) {
        if (groups[i].some(function (f) { return f.classList.contains("ia-visible"); })) {
          groups[i].forEach(function (f) { f.classList.remove("ia-visible"); });
          stepClickCounters.set(active, Math.max(0, curClick - 1));
          return true;
        }
      }
    }
    if (impressApi) impressApi.prev();
    return false;
  }

  // ---------- Dual-Screen Presenter Console (P) ----------
  var presenterWin = null;
  var presenterStartMs = Date.now();

  function getSlideNotesHtml(stepEl) {
    if (!stepEl) return "<em>No speaker notes for this slide.</em>";
    var aside = stepEl.querySelector(".ia-speaker-notes");
    return aside && aside.innerHTML.trim()
      ? aside.innerHTML
      : "<em>No speaker notes for this slide.</em>";
  }

  function getNextSlideInfo(activeId) {
    var steps = Array.prototype.slice.call(document.querySelectorAll("#impress .step"));
    for (var i = 0; i < steps.length; i++) {
      if (steps[i].id === activeId && i + 1 < steps.length) {
        var nxt = steps[i + 1];
        var titleEl = nxt.querySelector(".ia-slide-title, h1, h2");
        return (titleEl ? titleEl.textContent.trim() : nxt.id) + " (#" + nxt.id + ")";
      }
    }
    return "End of presentation";
  }

  function syncPresenterConsole(activeStep) {
    if (!presenterWin || presenterWin.closed || !activeStep) return;
    var doc = presenterWin.document;
    var curTitleEl = activeStep.querySelector(".ia-slide-title, h1, h2");
    var curLabel = (curTitleEl ? curTitleEl.textContent.trim() : activeStep.id) + " (#" + activeStep.id + ")";
    var curNode = doc.getElementById("ia-pc-current");
    var nxtNode = doc.getElementById("ia-pc-next");
    var notesNode = doc.getElementById("ia-pc-notes");
    if (curNode) curNode.textContent = curLabel;
    if (nxtNode) nxtNode.textContent = getNextSlideInfo(activeStep.id);
    if (notesNode) notesNode.innerHTML = getSlideNotesHtml(activeStep);
  }

  function openPresenterConsole() {
    if (presenterWin && !presenterWin.closed) {
      presenterWin.focus();
      syncPresenterConsole(document.querySelector("#impress .step.active"));
      return;
    }
    presenterWin = window.open("", "impress_again_presenter", "width=880,height=640");
    if (!presenterWin) return;
    presenterStartMs = Date.now();
    var htmlDoc = [
      "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Presenter Console</title><style>",
      "body{margin:0;padding:20px;font-family:system-ui,sans-serif;background:#0f172a;color:#f1f5f9;display:grid;grid-template-rows:auto auto 1fr;gap:14px;height:100vh;box-sizing:border-box}",
      ".top{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #334155;padding-bottom:10px}",
      ".timers{display:flex;gap:16px;font-family:monospace;font-size:1.25rem}",
      "#ia-pc-elapsed{cursor:pointer;color:#38bdf8}",
      ".meta{display:grid;grid-template-columns:1fr 1fr;gap:12px}",
      ".card{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:12px}",
      ".label{font-size:.75rem;text-transform:uppercase;color:#94a3b8;margin-bottom:4px}",
      "#ia-pc-notes{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:16px;overflow:auto;font-size:1.15rem;line-height:1.55}",
      "button{background:#38bdf8;color:#0f172a;border:none;border-radius:8px;padding:6px 14px;font-weight:700;cursor:pointer;margin-left:6px}",
      "</style></head><body>",
      "<div class='top'><div><strong>Presenter Console</strong><button id='pc-prev'>◀ Prev</button><button id='pc-next'>Next ▶</button></div>",
      "<div class='timers'><span id='ia-pc-clock'>--:--:--</span><span id='ia-pc-elapsed' title='Click to reset timer'>00:00</span></div></div>",
      "<div class='meta'><div class='card'><div class='label'>Current Slide</div><div id='ia-pc-current'></div></div>",
      "<div class='card'><div class='label'>Next Slide</div><div id='ia-pc-next'></div></div></div>",
      "<div id='ia-pc-notes'></div>",
      "</body></html>",
    ].join("");
    presenterWin.document.open();
    presenterWin.document.write(htmlDoc);
    presenterWin.document.close();

    var pDoc = presenterWin.document;
    pDoc.getElementById("pc-prev").addEventListener("click", function () { retreatFragmentOrPrev(); });
    pDoc.getElementById("pc-next").addEventListener("click", function () { advanceFragmentOrNext(); });
    pDoc.getElementById("ia-pc-elapsed").addEventListener("click", function () { presenterStartMs = Date.now(); });

    var timerId = presenterWin.setInterval(function () {
      if (!presenterWin || presenterWin.closed) {
        clearInterval(timerId);
        return;
      }
      var now = new Date();
      var clk = pDoc.getElementById("ia-pc-clock");
      if (clk) clk.textContent = now.toTimeString().slice(0, 8);
      var diff = Math.floor((Date.now() - presenterStartMs) / 1000);
      var mm = String(Math.floor(diff / 60)).padStart(2, "0");
      var ss = String(diff % 60).padStart(2, "0");
      var el = pDoc.getElementById("ia-pc-elapsed");
      if (el) el.textContent = mm + ":" + ss;
    }, 500);

    syncPresenterConsole(document.querySelector("#impress .step.active"));
  }

  // ---------- On-Slide Laser Pointer (L) & Chalkboard Drawing (D, C to clear) ----------
  var laserActive = false;
  var drawActive = false;
  var laserDot = null;
  var drawCanvas = null;
  var drawCtx = null;
  var drawToolbar = null;
  var drawColor = "#38bdf8";
  var isDrawingStroke = false;

  function ensureAnnotationLayer() {
    if (!laserDot) {
      laserDot = document.createElement("div");
      laserDot.id = "ia-laser-dot";
      laserDot.className = "ia-laser-dot";
      laserDot.hidden = true;
      document.body.appendChild(laserDot);
    }
    if (!drawCanvas) {
      drawCanvas = document.createElement("canvas");
      drawCanvas.id = "ia-draw-canvas";
      drawCanvas.className = "ia-draw-canvas";
      drawCanvas.hidden = true;
      document.body.appendChild(drawCanvas);
      drawCtx = drawCanvas.getContext("2d");

      function resizeCanvas() {
        drawCanvas.width = window.innerWidth;
        drawCanvas.height = window.innerHeight;
      }
      resizeCanvas();
      window.addEventListener("resize", resizeCanvas);

      drawCanvas.addEventListener("pointerdown", function (ev) {
        if (!drawActive || !drawCtx) return;
        isDrawingStroke = true;
        drawCtx.strokeStyle = drawColor;
        drawCtx.lineWidth = 3.5;
        drawCtx.lineCap = "round";
        drawCtx.lineJoin = "round";
        drawCtx.beginPath();
        drawCtx.moveTo(ev.clientX, ev.clientY);
      });
      drawCanvas.addEventListener("pointermove", function (ev) {
        if (!drawActive || !isDrawingStroke || !drawCtx) return;
        drawCtx.lineTo(ev.clientX, ev.clientY);
        drawCtx.stroke();
      });
      window.addEventListener("pointerup", function () {
        isDrawingStroke = false;
      });
    }
    if (!drawToolbar) {
      drawToolbar = document.createElement("div");
      drawToolbar.id = "ia-draw-toolbar";
      drawToolbar.className = "ia-draw-toolbar";
      drawToolbar.hidden = true;
      ["#38bdf8", "#f43f5e", "#facc15", "#34d399", "#f8fafc"].forEach(function (hex) {
        var swatch = document.createElement("button");
        swatch.type = "button";
        swatch.className = "ia-draw-swatch";
        swatch.style.background = hex;
        swatch.title = "Color " + hex;
        swatch.addEventListener("click", function () { drawColor = hex; });
        drawToolbar.appendChild(swatch);
      });
      var clearBtn = document.createElement("button");
      clearBtn.type = "button";
      clearBtn.className = "ia-draw-clear";
      clearBtn.textContent = "Clear (C)";
      clearBtn.addEventListener("click", clearDrawing);
      drawToolbar.appendChild(clearBtn);
      document.body.appendChild(drawToolbar);
    }
  }

  function clearDrawing() {
    if (drawCtx && drawCanvas) {
      drawCtx.clearRect(0, 0, drawCanvas.width, drawCanvas.height);
    }
  }

  function toggleLaser() {
    ensureAnnotationLayer();
    laserActive = !laserActive;
    laserDot.hidden = !laserActive;
    document.body.classList.toggle("ia-laser-on", laserActive);
  }

  function toggleDraw() {
    ensureAnnotationLayer();
    drawActive = !drawActive;
    drawCanvas.hidden = !drawActive;
    drawToolbar.hidden = !drawActive;
    document.body.classList.toggle("ia-draw-on", drawActive);
  }

  document.addEventListener("pointermove", function (ev) {
    if (laserActive && laserDot) {
      laserDot.style.transform = "translate(" + ev.clientX + "px, " + ev.clientY + "px)";
    }
  });

  // ---------- Interactive Graph SVG renderer (used in HUD mini-map & overview nav slide) ----------
  function renderGraphSvg(container, activeId, width, height) {
    if (!graphData || !graphData.nodes || !graphData.nodes.length) return;
    var nodes = graphData.nodes;
    var edges = graphData.edges || [];

    var minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    nodes.forEach(function (n) {
      if (n.x < minX) minX = n.x;
      if (n.x > maxX) maxX = n.x;
      if (n.y < minY) minY = n.y;
      if (n.y > maxY) maxY = n.y;
    });
    var spanX = Math.max(1, maxX - minX);
    var spanY = Math.max(1, maxY - minY);
    var pad = 32;

    var posMap = {};
    nodes.forEach(function (n) {
      var px = nodes.length === 1 ? width / 2 : pad + ((n.x - minX) / spanX) * (width - pad * 2);
      var py = nodes.length === 1 ? height / 2 : pad + ((n.y - minY) / spanY) * (height - pad * 2);
      posMap[n.id] = { x: px, y: py, node: n };
    });

    var parts = [
      '<svg viewBox="0 0 ' + width + " " + height + '" width="100%" height="' + height + '" xmlns="http://www.w3.org/2000/svg">',
    ];

    edges.forEach(function (e) {
      var s = posMap[e.source];
      var t = posMap[e.target];
      if (!s || !t) return;
      parts.push(
        '<line x1="' + s.x.toFixed(1) + '" y1="' + s.y.toFixed(1) +
        '" x2="' + t.x.toFixed(1) + '" y2="' + t.y.toFixed(1) +
        '" stroke="rgba(148,163,184,0.42)" stroke-width="1.6" />'
      );
    });

    nodes.forEach(function (n) {
      var p = posMap[n.id];
      var isActive = n.id === activeId;
      var fill = isActive ? "#38bdf8" : n.generated ? "#818cf8" : "#475569";
      var r = isActive ? 9 : 6.5;
      parts.push(
        '<g class="ia-graph-node" data-slide-target="' + escapeHtml(n.id) + '">' +
        '<circle cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="' + r +
        '" fill="' + fill + '" stroke="#f8fafc" stroke-width="' + (isActive ? "2" : "1") + '"/>' +
        '<title>' + escapeHtml(n.label + " (#" + n.id + ")") + "</title>" +
        '<text x="' + p.x.toFixed(1) + '" y="' + (p.y - 11).toFixed(1) +
        '" text-anchor="middle" fill="#cbd5e1" font-size="10">' +
        escapeHtml(n.label.slice(0, 18)) +
        "</text></g>"
      );
    });
    parts.push("</svg>");
    container.innerHTML = parts.join("");

    container.querySelectorAll(".ia-graph-node[data-slide-target]").forEach(function (gEl) {
      gEl.addEventListener("click", function () {
        if (impressApi) impressApi.goto(gEl.dataset.slideTarget);
      });
    });
  }

  function updateHud(activeId) {
    var hud = document.getElementById("ia-nav-hud");
    if (!hud || !graphData) return;

    var nodeMap = {};
    (graphData.nodes || []).forEach(function (n) { nodeMap[n.id] = n; });
    var cur = nodeMap[activeId];
    var curEl = document.getElementById("ia-hud-current");
    if (curEl) {
      curEl.textContent = cur ? cur.label + " (#" + cur.id + ")" : activeId;
    }

    var linksEl = document.getElementById("ia-hud-links");
    if (linksEl) {
      linksEl.innerHTML = "";
      (graphData.edges || []).forEach(function (e) {
        if (e.source === activeId && nodeMap[e.target]) {
          var btn = document.createElement("button");
          btn.type = "button";
          btn.className = "ia-hud-link-btn outgoing";
          btn.textContent = "→ " + (e.label || nodeMap[e.target].label);
          btn.addEventListener("click", function () {
            if (impressApi) impressApi.goto(e.target);
          });
          linksEl.appendChild(btn);
        } else if (e.target === activeId && nodeMap[e.source]) {
          var backBtn = document.createElement("button");
          backBtn.type = "button";
          backBtn.className = "ia-hud-link-btn incoming";
          backBtn.textContent = "← " + (e.label || nodeMap[e.source].label);
          backBtn.addEventListener("click", function () {
            if (impressApi) impressApi.goto(e.source);
          });
          linksEl.appendChild(backBtn);
        }
      });
    }

    var minimap = document.getElementById("ia-hud-minimap");
    if (minimap && !minimap.hidden) {
      renderGraphSvg(minimap, activeId, 288, 170);
    }

    document.querySelectorAll(".ia-nav-graph-canvas").forEach(function (canvas) {
      renderGraphSvg(canvas, activeId, 960, 260);
    });
  }

  function hydrateStep(stepEl) {
    if (!stepEl) return;
    renderPlantUmlInScope(stepEl);
    renderGraphvizInScope(stepEl);
    renderMermaidInScope(stepEl);
    renderCsvTablesInScope(stepEl);
    renderD3InScope(stepEl);
    renderMathInScope(stepEl);
    activateColladaInStep(stepEl);
    activateVideosInStep(stepEl);
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function wireUiControls() {
    // Internal slide links `[label](#slide-id)` and navigation cards
    document.addEventListener("click", function (ev) {
      var link = ev.target && ev.target.closest ? ev.target.closest("a.ia-slide-link[data-slide-target]") : null;
      if (link && impressApi) {
        ev.preventDefault();
        impressApi.goto(link.dataset.slideTarget);
      }
    });

    var prevBtn = document.getElementById("ia-hud-prev");
    if (prevBtn) prevBtn.addEventListener("click", function () { retreatFragmentOrPrev(); });
    var nextBtn = document.getElementById("ia-hud-next");
    if (nextBtn) nextBtn.addEventListener("click", function () { advanceFragmentOrNext(); });
    var overviewBtn = document.getElementById("ia-hud-overview");
    if (overviewBtn) overviewBtn.addEventListener("click", function () { if (impressApi) impressApi.goto("nav-overview"); });
    var presenterBtn = document.getElementById("ia-hud-presenter");
    if (presenterBtn) presenterBtn.addEventListener("click", openPresenterConsole);
    var laserBtn = document.getElementById("ia-hud-laser");
    if (laserBtn) laserBtn.addEventListener("click", toggleLaser);
    var drawBtn = document.getElementById("ia-hud-draw");
    if (drawBtn) drawBtn.addEventListener("click", toggleDraw);

    // Keyboard shortcuts for fragments, presenter console (P), laser (L), drawing (D / C)
    document.addEventListener("keydown", function (ev) {
      var tag = ev.target && ev.target.tagName ? ev.target.tagName.toLowerCase() : "";
      if (tag === "input" || tag === "textarea" || tag === "select" || (ev.target && ev.target.isContentEditable)) {
        return;
      }
      if (ev.metaKey || ev.ctrlKey || ev.altKey) return;

      var key = ev.key;
      if (key === "p" || key === "P") {
        ev.preventDefault();
        openPresenterConsole();
      } else if (key === "l" || key === "L") {
        ev.preventDefault();
        toggleLaser();
      } else if (key === "d" || key === "D") {
        ev.preventDefault();
        toggleDraw();
      } else if ((key === "c" || key === "C") && drawActive) {
        ev.preventDefault();
        clearDrawing();
      } else if (key === " " || key === "ArrowRight" || key === "ArrowDown" || key === "PageDown") {
        var active = document.querySelector("#impress .step.active");
        if (hasPendingSlideSteps(active)) {
          ev.preventDefault();
          ev.stopPropagation();
          advanceFragmentOrNext();
        }
      } else if (key === "ArrowLeft" || key === "ArrowUp" || key === "PageUp") {
        var activePrev = document.querySelector("#impress .step.active");
        if (hasRevealedSlideSteps(activePrev)) {
          ev.preventDefault();
          ev.stopPropagation();
          retreatFragmentOrPrev();
        }
      }
    }, true);

    var toggleMapBtn = document.getElementById("ia-hud-toggle-map");
    var minimap = document.getElementById("ia-hud-minimap");
    if (toggleMapBtn && minimap) {
      toggleMapBtn.addEventListener("click", function () {
        minimap.hidden = !minimap.hidden;
        if (!minimap.hidden) {
          var active = document.querySelector(".step.active");
          renderGraphSvg(minimap, active ? active.id : graphData.firstSlide, 288, 170);
        }
      });
    }
  }

  // ---------- Lifecycle hooks ----------
  document.addEventListener("impress:stepenter", function (event) {
    var stepEl = event.target;
    hydrateStep(stepEl);
    updateHud(stepEl.id);
    syncPresenterConsole(stepEl);
    runWaapiTimelines(stepEl, "enter");
  });

  document.addEventListener("impress:stepleave", function (event) {
    pauseMediaInStep(event.target);
  });

  document.addEventListener("impress-again:mask", function (event) {
    pauseMediaInStep(event.target);
  });

  document.addEventListener("impress-again:unmask", function (event) {
    var stepEl = event.target;
    renderPlantUmlInScope(stepEl);
    renderGraphvizInScope(stepEl);
    renderCsvTablesInScope(stepEl);
    renderD3InScope(stepEl);
    renderMathInScope(stepEl);
    initVideoPlayersInScope(stepEl);
  });

  document.addEventListener("impress-again:maskupdated", function (event) {
    var statusEl = document.getElementById("ia-hud-status");
    if (statusEl && event.detail && graphData) {
      var total = (graphData.nodes || []).length;
      statusEl.textContent =
        "Mask: " +
        event.detail.mode +
        (event.detail.mode === "hops" ? "(" + event.detail.hops + ")" : "") +
        " · Visible: " +
        event.detail.visibleCount +
        "/" +
        total +
        " · Engine: " +
        event.detail.engine.toUpperCase();
    }
  });

  function boot() {
    loadGraphData();
    wireUiControls();
    if (typeof window.impress === "function") {
      impressApi = window.impress();
      impressApi.init();
      // Hydrate initially visible (unmasked) steps right away
      document.querySelectorAll("#impress .step:not(.ia-masked)").forEach(function (el) {
        renderPlantUmlInScope(el);
        renderGraphvizInScope(el);
        renderCsvTablesInScope(el);
        renderD3InScope(el);
        renderMathInScope(el);
        initVideoPlayersInScope(el);
      });
      var active = document.querySelector("#impress .step.active") || document.querySelector("#impress .step");
      if (active) {
        hydrateStep(active);
        updateHud(active.id);
      }
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})(document, window);
