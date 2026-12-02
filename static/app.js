(function ($) {
  "use strict";

  const state = {
    token: sessionStorage.getItem("nt_token") || "",
    username: sessionStorage.getItem("nt_user") || "",
    role: sessionStorage.getItem("nt_role") || "",
  };

  function showToast(msg) {
    const $t = $("<div>").addClass("toast").text(msg);
    $("#toastStack").append($t);
    setTimeout(function () {
      $t.fadeOut(250, function () { $(this).remove(); });
    }, 3000);
  }

  function apiFetch(path, options) {
    const opts = Object.assign({ method: "GET", headers: {} }, options || {});
    if (state.token) {
      opts.headers["Authorization"] = "Bearer " + state.token;
    }
    return fetch(path, opts).then(async function (res) {
      const data = await res.json().catch(function () {
        return { detail: "Invalid JSON response" };
      });
      if (!res.ok) {
        if (res.status === 401) clearAuth();
        throw new Error(data.detail || "Request failed");
      }
      return data;
    });
  }

  function setAuth(token, user) {
    state.token = token;
    state.username = user.username;
    state.role = user.role;
    sessionStorage.setItem("nt_token", token);
    sessionStorage.setItem("nt_user", user.username);
    sessionStorage.setItem("nt_role", user.role);
    syncUi();
  }

  function clearAuth() {
    state.token = "";
    state.username = "";
    state.role = "";
    sessionStorage.removeItem("nt_token");
    sessionStorage.removeItem("nt_user");
    sessionStorage.removeItem("nt_role");
    syncUi();
  }

  function syncUi() {
    const ok = Boolean(state.token);
    $("#authCard").toggleClass("hidden", ok);
    $("#logoutBtn").toggleClass("hidden", !ok);
    $("#traceBtn, #verifyChainBtn").prop("disabled", !ok);
    if (ok) {
      $("#userPill").removeClass("pill-muted").addClass("pill-ok").text(state.username + " (" + state.role + ")");
    } else {
      $("#userPill").removeClass("pill-ok").addClass("pill-muted").text("Signed Out");
    }
  }

  function renderTrace(data) {
    const res = data.result;
    const orig = res.original_article;
    const ledger = data.ledger;

    $("#resultSection").removeClass("hidden");
    $("#kpiOriginSource").text(orig.source ? orig.source.name : "Primary Wire");
    $("#kpiOriginDate").text(orig.publishedAt || "--");
    $("#kpiConfidence").text(String(res.confidence_score) + " / 100");
    $("#kpiFeedMode").text("Feed: " + data.feed_mode);
    $("#kpiSourcesCount").text(String(res.metrics.corroborating_sources));
    $("#kpiSubjectivity").text("Subjectivity: " + res.metrics.origin_subjectivity);
    $("#kpiBlockIdx").text("#" + ledger.block_index);
    $("#kpiNetwork").text(ledger.network);

    $("#originTitle").text(orig.title || "--");
    $("#receiptBlockHash").text(ledger.block_hash);
    $("#receiptTxHash").text(ledger.tx_hash);

    const $tl = $("#timelineList").empty();
    (res.timeline || []).forEach(function (hop) {
      const $item = $("<div>").addClass("timeline-item");
      const $top = $("<div>").addClass("timeline-top").append(
        $("<span>").addClass("pill pill-purple").text("#" + hop.hop + " " + hop.role),
        $("<span>").addClass("muted small").text(hop.time)
      );
      $item.append(
        $top,
        $("<strong>").text(hop.title),
        $("<span>").addClass("muted small").text(hop.source + " • Subjectivity: " + hop.subjectivity + " • Similarity: " + hop.lexical_similarity)
      );
      $tl.append($item);
    });
  }

  function refreshLedger() {
    if (!state.token) return Promise.resolve();
    return Promise.all([apiFetch("/api/traces?limit=15"), apiFetch("/api/verify-chain")]).then(function ([hist, ver]) {
      const $tbody = $("#historyBody").empty();
      (hist.traces || []).forEach(function (t) {
        $tbody.append(
          $("<tr>").append(
            $("<td>").text("#" + (t.block_index || t.id)),
            $("<td>").text(t.query),
            $("<td>").text(t.primary_source),
            $("<td>").text(String(t.confidence_score) + "%"),
            $("<td>").addClass("mono").text((t.block_hash || "").slice(0, 16) + "...")
          )
        );
      });
      const intact = Boolean(ver.chain_intact);
      $("#chainPill")
        .toggleClass("pill-ok", intact)
        .toggleClass("pill-muted", !intact)
        .text(intact ? "Chain Verified (" + ver.verified_blocks + " blks)" : "Chain Anomaly");
      $("#chainIntegrityText")
        .toggleClass("pill-ok", intact)
        .text(intact ? "SHA-256 Chain Intact" : "Chain Broken");
    });
  }

  function runTrace(query) {
    return apiFetch("/api/trace", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: query }),
    })
      .then(function (data) {
        renderTrace(data);
        showToast("Anchored cryptographic proof block #" + data.ledger.block_index);
        return refreshLedger();
      })
      .catch(function (err) {
        showToast(err.message);
      });
  }

  $(function () {
    syncUi();

    $("#demoLoginBtn").on("click", function () {
      apiFetch("/api/auth/demo", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role: "analyst" }),
      })
        .then(function (data) {
          setAuth(data.access_token, data.user);
          showToast("Signed in as Demo Analyst.");
          return runTrace("Solid state battery breakthrough");
        })
        .catch(function (err) {
          showToast(err.message);
        });
    });

    $("#loginForm").on("submit", function (e) {
      e.preventDefault();
      apiFetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: $("#loginUsername").val().trim(),
          password: $("#loginPassword").val(),
        }),
      })
        .then(function (data) {
          setAuth(data.access_token, data.user);
          return refreshLedger();
        })
        .catch(function (err) {
          showToast(err.message);
        });
    });

    $("#logoutBtn").on("click", function () {
      clearAuth();
      $("#resultSection").addClass("hidden");
      showToast("Signed out cleanly.");
    });

    $("#traceForm").on("submit", function (e) {
      e.preventDefault();
      const q = $("#queryInput").val().trim();
      if (q) runTrace(q);
    });

    $(".preset-btn").on("click", function () {
      const q = $(this).data("q");
      $("#queryInput").val(q);
      if (state.token) runTrace(q);
    });

    $("#verifyChainBtn").on("click", function () {
      refreshLedger().then(function () {
        showToast("Hash-chain cryptographic verification complete.");
      });
    });

    if (state.token) {
      refreshLedger();
    }
  });
})(jQuery);
