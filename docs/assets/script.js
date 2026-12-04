/* CLAUDIOS – assets/script.js
 * Deutsch / Englisch · Scrollspy · Prüfkatalog · Logo-Auswahl
 * GitHub-Dashboard
 */
(function () {
  'use strict';

  var CONFIG = {
    repository: 'conejito-vipe/CLAUDIOS---Website-Checks-SEO-Diagnostics',
    totalChecks: 118,
    cacheTTL: 15 * 60 * 1000,
    timeout: 15000,
    dataURL: 'assets/checks.json',
    maxImageSize: 15 * 1024 * 1024
  };

  var TEXT = {
    de: {
      all: 'Alle Gruppen',
      why: 'Warum',
      logic: 'Prüflogik',
      fix: 'Behebung',
      kind: 'Art',
      profiles: 'Profile',
      refs: 'Quellen',
      file: 'Datei',
      loadingChecks: 'Lade Prüfungen …',
      checksError: 'Die Prüfungen konnten nicht geladen werden. Bitte die Seite neu laden.',
      groups: 'Prüfgruppen',
      search: 'ID oder Begriff suchen …',
      results: '{n} von {total} Prüfungen',
      empty: 'Keine Prüfung passt zur Suche.',
      method: 'Methode',
      source: 'Quelle',
      needs: 'Braucht',
      note: 'Hinweis',
      incomplete: 'Weitere Prüfmetadaten sind in den bereitgestellten Informationen nicht enthalten.',
      loading: 'Lade GitHub-Zahlen …',
      error: 'GitHub-Zahlen konnten nicht geladen werden. Mögliche Ursachen: Netzwerkfehler oder API-Limit.',
      asOf: 'Datenstand: ',
      noRelease: 'Die GitHub-API liefert derzeit keine öffentlichen Releases.',
      imageError: 'Bitte eine gültige JPG-, PNG-, WebP-, GIF- oder AVIF-Datei bis 15 MB auswählen.',
      imageLoaded: 'Bild lokal geladen. Es wurde nicht hochgeladen.',
      title: 'CLAUDIOS – Website-Checks, SEO & Diagnostics',
      description: 'CLAUDIOS: Desktop-App für Windows und macOS mit 118 Website-Prüfungen für SEO, Diagnose, Sicherheit und Barrierefreiheit.'
    },
    en: {
      all: 'All groups',
      why: 'Why',
      logic: 'Evaluation logic',
      fix: 'Fix',
      kind: 'Type',
      profiles: 'Profiles',
      refs: 'Sources',
      file: 'File',
      loadingChecks: 'Loading checks …',
      checksError: 'The checks could not be loaded. Please reload the page.',
      groups: 'Check groups',
      search: 'Search by ID or term …',
      results: '{n} of {total} checks',
      empty: 'No check matches your search.',
      method: 'Method',
      source: 'Source',
      needs: 'Needs',
      note: 'Note',
      incomplete: 'Further check metadata is not included in the supplied information.',
      loading: 'Loading GitHub figures …',
      error: 'GitHub figures could not be loaded. Possible causes: network error or API rate limit.',
      asOf: 'Data as of: ',
      noRelease: 'The GitHub API currently returns no public releases.',
      imageError: 'Please choose a valid JPG, PNG, WebP, GIF or AVIF file no larger than 15 MB.',
      imageLoaded: 'Image loaded locally. It was not uploaded.',
      title: 'CLAUDIOS – Website Checks, SEO & Diagnostics',
      description: 'CLAUDIOS: a desktop app for Windows and macOS with 118 website checks for SEO, diagnostics, security and accessibility.'
    }
  };

  /* Die Prüfungen kommen aus assets/checks.json (wird bei jedem Release aus dem Quellcode erzeugt). */
  var GROUPS = {};
  var CHECKS = [];
  var LOAD_ERROR = false;

  var KIND = {
    passive: { de: 'passiv', en: 'passive' },
    active: { de: 'aktiv (sendet zusätzliche Anfragen)', en: 'active (sends additional requests)' }
  };
  var PROFILE = {
    quick: { de: 'Schnell', en: 'Quick' },
    standard: { de: 'Standard', en: 'Standard' },
    deep: { de: 'Tief', en: 'Deep' }
  };
  var SOURCE = {
    local: { de: 'lokal', en: 'local' },
    network: { de: 'Netzwerk (über den Gatekeeper)', en: 'Network (via the gatekeeper)' },
    tool: { de: 'externes Werkzeug', en: 'External tool' },
    gsc: { de: 'Google Search Console', en: 'Google Search Console' }
  };

  var state = {
    lang: 'de',
    query: '',
    group: '',
    openChecks: new Set(),
    imageStatus: '',
    stats: null,
    statsLoading: false,
    statsError: false
  };

  var translations = [];
  var ariaTranslations = [];
  var imageURL = '';
  var imageTicket = 0;
  var scheduleScrollspy = function () {};

  function $(selector, root) {
    return (root || document).querySelector(selector);
  }

  function $$(selector, root) {
    return Array.from((root || document).querySelectorAll(selector));
  }

  function make(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function local(value) {
    return typeof value === 'object'
      ? value[state.lang] || value.de || ''
      : String(value || '');
  }

  function t(key, values) {
    var result = TEXT[state.lang][key] || key;
    Object.keys(values || {}).forEach(function (name) {
      result = result.split('{' + name + '}').join(String(values[name]));
    });
    return result;
  }

  function read(key) {
    try {
      return localStorage.getItem(key);
    } catch (_) {
      return null;
    }
  }

  function write(key, value) {
    try {
      localStorage.setItem(key, value);
    } catch (_) {
      /* Speicherung ist optional. */
    }
  }

  /* ===== SPRACHE ===== */

  function setLanguage(value) {
    state.lang = String(value).toLowerCase().startsWith('en') ? 'en' : 'de';

    document.documentElement.lang = state.lang;
    write('claudios.language', state.lang);

    translations.forEach(function (entry) {
      entry.node.textContent = entry[state.lang];
    });

    ariaTranslations.forEach(function (entry) {
      entry.node.setAttribute('aria-label', entry[state.lang]);
    });

    $$('[data-lang]').forEach(function (button) {
      var active = button.dataset.lang === state.lang;
      button.classList.toggle('is-on', active);
      button.setAttribute('aria-pressed', String(active));
    });

    document.title = t('title');

    var description = $('meta[name="description"]');
    if (description) description.content = t('description');

    var search = $('#check-search');
    if (search) search.placeholder = t('search');

    renderCatalog();
    renderImageStatus();
    renderStats();
    scheduleScrollspy();
  }

  function initLanguage() {
    $$('[data-en]').forEach(function (node) {
      translations.push({
        node: node,
        de: node.textContent,
        en: node.dataset.en
      });
    });

    $$('[data-aria-en]').forEach(function (node) {
      ariaTranslations.push({
        node: node,
        de: node.getAttribute('aria-label'),
        en: node.dataset.ariaEn
      });
    });

    $$('[data-lang]').forEach(function (button) {
      button.addEventListener('click', function () {
        setLanguage(button.dataset.lang);
      });
    });

    setLanguage(read('claudios.language') || document.documentElement.lang);
  }

  /* ===== PRÜFKATALOG ===== */

  function groupOf(check) {
    return check.kategorie || check.id.split('-')[0];
  }

  function label(map, key) {
    var entry = map[key];
    return entry ? local(entry) : String(key || '');
  }

  function matchesSearch(check) {
    if (!state.query) return true;

    var haystack = [
      check.id,
      local(check.title),
      local(check.why),
      local(check.method),
      local(check.logic),
      local(check.fix),
      check.source,
      (check.needs || []).join(' ')
    ].join(' ').toLocaleLowerCase();

    return haystack.includes(state.query.toLocaleLowerCase().trim());
  }

  function renderCatalog() {
    var groups = $('#catalog-groups');
    var cards = $('#catalog-cards');
    var result = $('#catalog-result');

    if (!groups || !cards || !result) return;

    groups.replaceChildren();
    cards.replaceChildren();

    result.textContent = LOAD_ERROR ? t('checksError') : (CHECKS.length ? '' : t('loadingChecks'));

    groups.appendChild(make('p', 'gnav-title', t('groups')));

    [''].concat(Object.keys(GROUPS)).forEach(function (group) {
      var button = make('button', 'gitem');
      var active = state.group === group;

      var count = CHECKS.filter(function (check) {
        return matchesSearch(check) && (!group || groupOf(check) === group);
      }).length;

      button.type = 'button';
      button.dataset.group = group;
      button.classList.toggle('is-on', active);
      button.classList.toggle('is-zero', count === 0);
      button.setAttribute('aria-pressed', String(active));

      button.append(
        make('span', 'gn', group || 'ALL'),
        make('span', 'gt', group ? local(GROUPS[group]) : t('all')),
        make('span', 'gc', String(count))
      );

      button.addEventListener('click', function () {
        state.group = group;
        renderCatalog();

        var replacement = $$('button', groups).find(function (node) {
          return node.dataset.group === group;
        });

        if (replacement) replacement.focus();
        scheduleScrollspy();
      });

      groups.appendChild(button);
    });

    var visible = CHECKS.filter(function (check) {
      return matchesSearch(check) &&
        (!state.group || groupOf(check) === state.group);
    });

    visible.forEach(function (check) {
      var card = make('details', 'card');
      card.open = state.openChecks.has(check.id);

      var summary = make('summary');
      var row = make('span', 'card-row');
      var arrow = make('span', 'card-arrow', '+');

      arrow.setAttribute('aria-hidden', 'true');

      row.append(
        make('span', 'card-id', check.id),
        arrow
      );

      summary.append(
        row,
        make('span', 'card-title', local(check.title))
      );

      card.appendChild(summary);

      var description = make('dl', 'detail');

      function field(label, value) {
        if (!value) return;
        description.append(
          make('dt', '', label),
          make('dd', '', value)
        );
      }

      field(t('why'), local(check.why));
      field(t('method'), local(check.method));
      field(t('logic'), local(check.logic));
      field(t('fix'), local(check.fix));
      field(t('kind'), label(KIND, check.kind));
      field(t('profiles'), (check.profiles || []).map(function (p) { return label(PROFILE, p); }).join(', '));
      field(t('source'), label(SOURCE, check.source));
      field(t('needs'), (check.needs || []).join(', '));
      field(t('file'), check.datei);

      if (check.refs && check.refs.length) {
        var refs = make('dd');
        check.refs.forEach(function (url) {
          if (typeof url !== 'string' || url.indexOf('https://') !== 0) return;
          var link = make('a', '', url);
          link.href = url;
          link.target = '_blank';
          link.rel = 'noopener noreferrer';
          refs.appendChild(link);
          refs.appendChild(document.createElement('br'));
        });
        if (refs.childNodes.length) {
          description.append(make('dt', '', t('refs')), refs);
        }
      }

      card.appendChild(description);

      card.addEventListener('toggle', function () {
        if (card.open) {
          state.openChecks.add(check.id);
        } else {
          state.openChecks.delete(check.id);
        }
        scheduleScrollspy();
      });

      cards.appendChild(card);
    });

    if (!visible.length) {
      cards.appendChild(make('p', 'empty', t('empty')));
    }

    if (CHECKS.length) {
      result.textContent = t('results', {
        n: visible.length,
        total: CONFIG.totalChecks
      });
    }
  }

  function initCatalog() {
    var input = $('#check-search');
    var clear = $('#search-clear');
    var reset = $('#catalog-reset');

    if (!input || !clear || !reset) return;

    function updateSearch() {
      state.query = input.value;
      clear.hidden = !input.value;
      input.closest('.searchbox').classList.toggle('has-text', Boolean(input.value));
      renderCatalog();
      scheduleScrollspy();
    }

    input.addEventListener('input', updateSearch);

    clear.addEventListener('click', function () {
      input.value = '';
      updateSearch();
      input.focus();
    });

    reset.addEventListener('click', function () {
      state.group = '';
      input.value = '';
      updateSearch();
    });

    document.addEventListener('keydown', function (event) {
      var target = event.target;
      var editing = target instanceof Element &&
        (
          target.matches('input, textarea, select') ||
          target.isContentEditable
        );

      if (
        event.key === '/' &&
        !editing &&
        !event.ctrlKey &&
        !event.metaKey &&
        !event.altKey
      ) {
        event.preventDefault();
        input.focus();
      }

      if (event.key === 'Escape' && target === input) {
        input.value = '';
        updateSearch();
      }
    });
  }

  /* ===== LOGO / LOKALE BILDAUSWAHL ===== */

  function renderImageStatus() {
    var status = $('#banner-status');
    if (status) {
      status.textContent = state.imageStatus ? t(state.imageStatus) : '';
    }
  }

  function initImage() {
    var hero = $('.hero');
    var image = $('#hero-image');
    var input = $('#banner-file');

    if (!hero || !image || !input) return;

    var hint = $('.hero .hint');

    function visibility() {
      var shown = image.complete && image.naturalWidth > 0;
      image.hidden = !shown;
      // Auswahlhinweis und Schaltfläche nur, solange kein Bild zu sehen ist
      if (hint) hint.hidden = shown;
    }

    image.addEventListener('load', function () {
      visibility();
      scheduleScrollspy();
    });

    image.addEventListener('error', visibility);
    visibility();

    function status(key) {
      state.imageStatus = key;
      renderImageStatus();
    }

    function load(file) {
      if (!file) return;

      var ticket = ++imageTicket;

      if (
        !/^image\/(png|jpeg|webp|gif|avif)$/i.test(file.type) ||
        file.size > CONFIG.maxImageSize
      ) {
        status('imageError');
        return;
      }

      var url = URL.createObjectURL(file);
      var probe = new Image();

      probe.onload = function () {
        if (ticket !== imageTicket) {
          URL.revokeObjectURL(url);
          return;
        }

        if (imageURL) URL.revokeObjectURL(imageURL);

        imageURL = url;
        image.src = url;
        status('imageLoaded');
      };

      probe.onerror = function () {
        URL.revokeObjectURL(url);
        if (ticket === imageTicket) status('imageError');
      };

      probe.src = url;
    }

    input.addEventListener('change', function () {
      load(input.files && input.files[0]);
      input.value = '';
    });

    var depth = 0;

    hero.addEventListener('dragenter', function (event) {
      event.preventDefault();
      depth++;
      hero.classList.add('is-drag');
    });

    hero.addEventListener('dragover', function (event) {
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy';
    });

    hero.addEventListener('dragleave', function () {
      depth = Math.max(0, depth - 1);
      if (!depth) hero.classList.remove('is-drag');
    });

    hero.addEventListener('drop', function (event) {
      event.preventDefault();
      depth = 0;
      hero.classList.remove('is-drag');
      load(
        event.dataTransfer &&
        event.dataTransfer.files &&
        event.dataTransfer.files[0]
      );
    });

    window.addEventListener('pagehide', function (event) {
      if (!event.persisted && imageURL) {
        URL.revokeObjectURL(imageURL);
        imageURL = '';
      }
    });
  }

  /* ===== NAVIGATION / SCROLLSPY ===== */

  function initScrollspy() {
    var header = $('.nav');
    var menu = $('.menu');

    if (!header || !menu) return;

    var links = $$('a[href^="#"]', menu);

    var sections = links.map(function (link) {
      var id = link.getAttribute('href').slice(1);
      return { link: link, section: document.getElementById(id) };
    }).filter(function (entry) {
      return entry.section;
    });

    if (!sections.length) return;

    var scheduled = false;
    var activeLink = null;

    function update() {
      scheduled = false;

      var headerHeight = Math.ceil(header.getBoundingClientRect().height);

      document.documentElement.style.setProperty(
        '--nav-h',
        headerHeight + 'px'
      );

      /*
       * Aktiv wird der Abschnitt, dessen Anfang zuletzt die
       * Linie knapp unter der Navigation erreicht hat.
       */
      var activationLine = headerHeight + 40;
      var current = sections[0];

      sections.forEach(function (entry) {
        if (entry.section.getBoundingClientRect().top <= activationLine) {
          current = entry;
        }
      });

      /*
       * Am Dokumentende den letzten Abschnitt markieren,
       * auch wenn er kürzer als die Fensterhöhe ist.
       */
      var root = document.documentElement;
      var atBottom =
        window.scrollY + window.innerHeight >= root.scrollHeight - 4;

      if (atBottom) current = sections[sections.length - 1];

      if (activeLink === current.link) return;

      activeLink = current.link;

      sections.forEach(function (entry) {
        var active = entry.link === current.link;

        entry.link.classList.toggle('is-active', active);

        if (active) {
          entry.link.setAttribute('aria-current', 'location');
        } else {
          entry.link.removeAttribute('aria-current');
        }
      });

      /*
       * Nur das horizontale Menü verschieben.
       * Kein scrollIntoView, das die gesamte Seite bewegen könnte.
       */
      if (menu.scrollWidth > menu.clientWidth) {
        var itemRect = activeLink.getBoundingClientRect();
        var menuRect = menu.getBoundingClientRect();

        if (itemRect.left < menuRect.left || itemRect.right > menuRect.right) {
          menu.scrollLeft +=
            itemRect.left - menuRect.left -
            (menu.clientWidth - itemRect.width) / 2;
        }
      }
    }

    scheduleScrollspy = function () {
      if (scheduled) return;

      scheduled = true;
      window.requestAnimationFrame(update);
    };

    window.addEventListener('scroll', scheduleScrollspy, { passive: true });
    window.addEventListener('resize', scheduleScrollspy);
    window.addEventListener('hashchange', scheduleScrollspy);
    window.addEventListener('load', scheduleScrollspy);

    if ('ResizeObserver' in window) {
      var observer = new ResizeObserver(scheduleScrollspy);
      observer.observe(header);

      var main = $('main');
      if (main) observer.observe(main);
    }

    scheduleScrollspy();
  }

  /* ===== GITHUB-DASHBOARD ===== */

  function renderStats() {
    var downloads = $('#github-downloads');
    var stars = $('#github-stars');
    var status = $('#github-status');

    if (!downloads || !stars || !status) return;

    var format = new Intl.NumberFormat(
      state.lang === 'de' ? 'de-DE' : 'en-GB'
    );

    downloads.textContent = state.stats
      ? format.format(state.stats.downloads)
      : '–';

    stars.textContent = state.stats
      ? format.format(state.stats.stars)
      : '–';

    var messages = [];

    if (state.statsLoading) messages.push(t('loading'));
    if (state.statsError) messages.push(t('error'));

    if (state.stats) {
      if (state.stats.releases === 0) messages.push(t('noRelease'));

      messages.push(
        t('asOf') +
        new Intl.DateTimeFormat(
          state.lang === 'de' ? 'de-DE' : 'en-GB',
          { dateStyle: 'medium', timeStyle: 'short' }
        ).format(new Date(state.stats.at))
      );
    }

    status.textContent = messages.join(' ');
    status.classList.toggle('is-error', state.statsError);
  }

  async function fetchJSON(url) {
    var controller = new AbortController();

    var timer = setTimeout(function () {
      controller.abort();
    }, CONFIG.timeout);

    try {
      var response = await fetch(url, {
        signal: controller.signal,
        credentials: 'omit',
        referrerPolicy: 'no-referrer',
        headers: {
          Accept: 'application/vnd.github+json'
        }
      });

      if (!response.ok) {
        throw new Error('GitHub HTTP ' + response.status);
      }

      return await response.json();
    } finally {
      clearTimeout(timer);
    }
  }

  async function collectReleaseStats(base) {
    var downloads = 0;
    var releases = 0;

    for (var page = 1; ; page++) {
      var batch = await fetchJSON(
        base + '/releases?per_page=100&page=' + page
      );

      if (!Array.isArray(batch)) {
        throw new Error('Invalid GitHub releases response');
      }

      batch.forEach(function (release) {
        if (release.draft) return;

        if (!Array.isArray(release.assets)) {
          throw new Error('Invalid release assets');
        }

        releases++;

        release.assets.forEach(function (asset) {
          if (
            !Number.isFinite(asset.download_count) ||
            asset.download_count < 0
          ) {
            throw new Error('Invalid download count');
          }

          downloads += asset.download_count;
        });
      });

      if (batch.length < 100) {
        return { downloads: downloads, releases: releases };
      }
    }
  }

  function validStats(value) {
    return Boolean(
      value &&
      Number.isFinite(value.downloads) && value.downloads >= 0 &&
      Number.isFinite(value.stars) && value.stars >= 0 &&
      Number.isInteger(value.releases) && value.releases >= 0 &&
      Number.isFinite(value.at) && value.at > 0 &&
      value.at <= Date.now()
    );
  }

  async function loadStats() {
    if (!$('#github-status')) return;

    var key = 'claudios.github.v4.' + CONFIG.repository;

    try {
      var cached = JSON.parse(read(key) || 'null');

      if (validStats(cached)) {
        state.stats = cached;
        renderStats();

        if (Date.now() - cached.at < CONFIG.cacheTTL) return;
      }
    } catch (_) {
      /* Ungültigen Cache ignorieren. */
    }

    state.statsLoading = true;
    state.statsError = false;
    renderStats();

    var base = 'https://api.github.com/repos/' + CONFIG.repository;

    try {
      var values = await Promise.all([
        fetchJSON(base),
        collectReleaseStats(base)
      ]);

      var repository = values[0];
      var releases = values[1];

      if (
        !Number.isFinite(repository.stargazers_count) ||
        repository.stargazers_count < 0
      ) {
        throw new Error('Invalid star count');
      }

      state.stats = {
        downloads: releases.downloads,
        releases: releases.releases,
        stars: repository.stargazers_count,
        at: Date.now()
      };

      write(key, JSON.stringify(state.stats));
    } catch (error) {
      state.statsError = true;
      console.warn('CLAUDIOS: GitHub-Dashboard', error);
    } finally {
      state.statsLoading = false;
      renderStats();
      scheduleScrollspy();
    }
  }

  /* ===== START ===== */

  function loadChecks() {
    return fetch(CONFIG.dataURL, { cache: 'no-cache' })
      .then(function (response) {
        if (!response.ok) throw new Error('HTTP ' + response.status);
        return response.json();
      })
      .then(function (data) {
        if (!data || !Array.isArray(data.pruefungen) || !data.pruefungen.length) {
          throw new Error('checks.json ohne Prüfungen');
        }
        CHECKS = data.pruefungen;
        GROUPS = data.kategorien || {};
        if (data.anzahl) CONFIG.totalChecks = data.anzahl;
        renderCatalog();
        scheduleScrollspy();
      })
      .catch(function (error) {
        LOAD_ERROR = true;
        renderCatalog();
        console.error('CLAUDIOS: Prüfungen', error);
      });
  }

  function init() {
    /*
     * Module getrennt starten: Ein Fehler im Dashboard soll
     * die Sprachumschaltung nicht verhindern.
     */
    [
      initCatalog,
      initLanguage,
      initImage,
      initScrollspy
    ].forEach(function (task) {
      try {
        task();
      } catch (error) {
        console.error('CLAUDIOS: Initialisierung', error);
      }
    });

    loadChecks();

    loadStats().catch(function (error) {
      state.statsLoading = false;
      state.statsError = true;
      renderStats();
      console.error('CLAUDIOS: Dashboard', error);
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init, { once: true });
  } else {
    init();
  }
})();