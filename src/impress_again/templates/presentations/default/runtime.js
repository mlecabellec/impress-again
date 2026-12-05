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
    activateColladaInStep(stepEl);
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
    if (prevBtn) prevBtn.addEventListener("click", function () { if (impressApi) impressApi.prev(); });
    var nextBtn = document.getElementById("ia-hud-next");
    if (nextBtn) nextBtn.addEventListener("click", function () { if (impressApi) impressApi.next(); });
    var overviewBtn = document.getElementById("ia-hud-overview");
    if (overviewBtn) overviewBtn.addEventListener("click", function () { if (impressApi) impressApi.goto("nav-overview"); });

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
