(() => {
  const root = document.documentElement;
  const byId = id => document.getElementById(id);

  // Parse German (1.234,56 / 12,50) and dot-decimal (1.5 / 12.50 / 45000.50) numbers consistently.
  function parseLocaleNumber(raw, allowSigned = false) {
    const s = String(raw ?? '').trim().replace(/\s+/g, '');
    if (!s) return null;
    const neg = allowSigned && s.startsWith('-');
    const body = allowSigned ? s.replace(/^[+-]/, '') : s;
    let normalized;
    if (/^[1-9]\d{0,2}(?:\.\d{3})+(?:,\d+)?$/.test(body)) {
      normalized = body.replace(/\./g, '').replace(',', '.');
    } else if (/^\d+,\d+$/.test(body)) {
      normalized = body.replace(',', '.');
    } else if (/^\d+(?:\.\d+)?$/.test(body)) {
      normalized = body;
    } else {
      return NaN;
    }
    const v = Number(normalized);
    if (!Number.isFinite(v)) return NaN;
    return neg ? -v : v;
  }
  byId('mode').onclick = () => {
    root.dataset.mode = root.dataset.mode === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem('mamrelia-mode', root.dataset.mode); } catch {}
  };
  if (byId('privacy')) {
    const privacy = byId('privacy');
    privacy.setAttribute('aria-pressed', String(root.classList.contains('private')));
    privacy.onclick = () => {
      const on = root.classList.toggle('private');
      privacy.setAttribute('aria-pressed', String(on));
      try { sessionStorage.setItem('mamrelia-mask', on ? 'yes' : 'no'); } catch {}
    };
    const dialog = byId('palette');
    const input = dialog.querySelector('input');
    const suggestions = byId('suggestions');
    let timer, pending;
    byId('all-results').onclick = () => input.form.requestSubmit();
    input.addEventListener('input', () => {
      clearTimeout(timer);
      pending?.abort();
      const q = input.value.trim();
      byId('shortcuts').hidden = !!q;
      byId('results').hidden = !q;
      byId('matches').textContent = 'Suche läuft …';
      suggestions.replaceChildren();
      if (!q) return;
      timer = setTimeout(async () => {
        const controller = new AbortController();
        pending = controller;
        try {
          const response = await fetch(dialog.dataset.source, {
            method: 'POST', signal: controller.signal, body: new URLSearchParams({q}),
            headers: {'X-CSRFToken': dialog.dataset.token}
          });
          if (!response.ok || response.redirected) throw new Error();
          const data = await response.json();
          if (controller.signal.aborted) return;
          byId('matches').textContent = data.count ? data.count + ' Treffer' : 'Keine Treffer';
          for (const result of data.results) {
            const link = document.createElement('a');
            link.href = result.url;
            link.textContent = result.label;
            const info = document.createElement('small');
            info.textContent = result.detail;
            link.append(info);
            suggestions.append(link);
          }
        } catch {
          if (!controller.signal.aborted) byId('matches').textContent = 'Vorschau nicht verfügbar. Mit Enter weitersuchen.';
        }
      }, 180);
    });
    dialog.addEventListener('keydown', event => {
      if (!['ArrowDown', 'ArrowUp'].includes(event.key)) return;
      const choices = [input, ...dialog.querySelectorAll('.shortcuts:not([hidden]) a')];
      const current = choices.indexOf(document.activeElement);
      if (current < 0) return;
      event.preventDefault();
      choices[(current + (event.key === 'ArrowDown' ? 1 : -1) + choices.length) % choices.length].focus();
    });
    byId('find').onclick = () => dialog.showModal();
    byId('close').onclick = () => dialog.close();
    dialog.addEventListener('click', event => {
      if (event.target === dialog) dialog.close();
    });
    document.addEventListener('keydown', event => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        if (dialog.open) dialog.close();
        else dialog.showModal();
      }
    });
    const picker = document.querySelector('.period select');
    if (picker) picker.onchange = () => picker.form.requestSubmit();
    for (const sel of document.querySelectorAll('select.auto-submit')) {
      sel.onchange = () => sel.form.requestSubmit();
    }
  }
  if (byId('categories')) {
    const stdGroups = JSON.parse(byId('standard-categories')?.textContent || byId('categories').textContent);
    const extGroups = JSON.parse(byId('extended-categories')?.textContent || '{}');
    const euerMeta = JSON.parse(byId('euer-meta')?.textContent || '{}');
    const category = byId('id_category');
    const kind = byId('id_kind');
    const showAll = byId('show-all-categories');
    const toggleWrap = byId('cat-toggle-wrap');
    const hint = byId('category-euer-hint');

    function updateHint() {
      const m = euerMeta[category.value];
      if (hint) {
        hint.textContent = m ? `Anlage EÜR: ${m.kz} · ${m.row} — ${m.label}` : '';
      }
    }

    function update(autoReveal = false) {
      const current = category.value;
      const std = stdGroups[kind.value] || {};
      const ext = extGroups[kind.value] || {};
      const hasExt = Object.keys(ext).length > 0;
      if (toggleWrap) toggleWrap.hidden = !hasExt;
      if (autoReveal && showAll && hasExt && current in ext) showAll.checked = true;
      const includeExt = hasExt && showAll?.checked;

      byId('id_title').placeholder = {income:'z. B. Gruppenkurs',cost:'z. B. Miete Kursraum',deposit:'z. B. Startkapital',draw:'z. B. Privatentnahme'}[kind.value] || '';
      category.replaceChildren();
      if (includeExt) {
        const g1 = document.createElement('optgroup');
        g1.label = 'Häufige Kategorien';
        for (const [v, k] of Object.entries(std)) g1.append(new Option(k, v, false, v === current));
        const g2 = document.createElement('optgroup');
        g2.label = 'Weitere amtliche EÜR-Kategorien';
        for (const [v, k] of Object.entries(ext)) g2.append(new Option(k, v, false, v === current));
        category.append(g1, g2);
      } else {
        for (const [v, k] of Object.entries(std)) category.append(new Option(k, v, false, v === current));
      }
      byId('percent').hidden = kind.value !== 'cost';
      if (kind.value !== 'cost') byId('id_percent').value = '100';
      updateHint();
    }
    kind.onchange = () => update(false);
    category.onchange = updateHint;
    if (showAll) showAll.onchange = () => update(false);
    byId('entry')?.addEventListener('mamrelia:apply-category', event => {
      const detail = event.detail || {};
      if (detail.kind && detail.kind in stdGroups) kind.value = detail.kind;
      const ext = extGroups[kind.value] || {};
      if (detail.category && showAll && detail.category in ext) showAll.checked = true;
      update(false);
      if (detail.category) {
        for (const opt of category.options) {
          if (opt.value === detail.category) {
            category.value = detail.category;
            break;
          }
        }
      }
      updateHint();
    });
    update(true);
    const box = byId('id_pay_now');
    if (box) {
      box.onchange = () => { byId('paid').hidden = !box.checked; };
      box.onchange();
    }
  }
  const file = byId('id_file');
  if (file) {
    const zone = file.closest('.drop');
    zone.ondragover = event => {event.preventDefault(); zone.classList.add('over');};
    zone.ondragleave = () => zone.classList.remove('over');
    zone.ondrop = event => {
      event.preventDefault();
      zone.classList.remove('over');
      if (event.dataTransfer.files.length === 1) {
        file.files = event.dataTransfer.files;
        file.dispatchEvent(new Event('change'));
      }
    };
    const camBtn = byId('camera');
    if (camBtn) {
      camBtn.onclick = () => {
        file.setAttribute('capture', 'environment');
        file.setAttribute('accept','image/jpeg,image/png');
        file.click();
        setTimeout(() => {
          file.removeAttribute('capture');
          file.setAttribute('accept','.jpg,.jpeg,.png,.pdf,.xml');
        },500);
      };
    }

    const entryForm = byId('entry');
    const extractUrl = entryForm?.dataset.extractUrl;
    if (entryForm && extractUrl) {
      let extractPending;
      const statusBox = byId('extract-status');
      const statusTitle = byId('extract-title');
      const statusDetail = byId('extract-detail');
      const rawWrap = byId('extract-raw-wrap');
      const rawPre = byId('extract-raw-text');
      const extras = byId('entry-extras');
      const fieldLabels = {
        amount: 'Betrag',
        day: 'Datum',
        service_day: 'Leistungsdatum',
        due: 'Fälligkeit',
        reference: 'Belegnummer',
        partner: 'Partner',
        title: 'Titel',
        category: 'Kategorie',
      };

      file.addEventListener('change', async () => {
        extractPending?.abort();
        const chosen = file.files?.[0];
        if (!chosen) {
          if (statusBox) statusBox.hidden = true;
          return;
        }
        const controller = new AbortController();
        extractPending = controller;
        if (statusBox) {
          statusBox.hidden = false;
          statusBox.className = 'extract-banner alert';
          statusTitle.textContent = `„${chosen.name}“ wird automatisch ausgelesen …`;
          statusDetail.textContent = 'PDF-Text, E-Rechnung oder lokales OCR wird geprüft.';
          if (rawWrap) rawWrap.hidden = true;
        }
        try {
          const fd = new FormData();
          fd.append('file', chosen);
          const response = await fetch(extractUrl, {
            method: 'POST',
            signal: controller.signal,
            headers: {'X-CSRFToken': entryForm.dataset.token || ''},
            body: fd,
          });
          const data = await response.json();
          if (controller.signal.aborted) return;

          const f = data.fields || {};
          const filled = [];
          if (f.kind || f.category) {
            entryForm.dispatchEvent(new CustomEvent('mamrelia:apply-category', {
              detail: {kind: f.kind, category: f.category},
            }));
            if (f.category) filled.push(fieldLabels.category);
          }
          const map = [
            ['amount', 'id_amount'],
            ['title', 'id_title'],
            ['partner', 'id_partner'],
            ['day', 'id_day'],
            ['service_day', 'id_service_day'],
            ['due', 'id_due'],
            ['reference', 'id_reference'],
          ];
          for (const [key, inputId] of map) {
            const el = byId(inputId);
            if (el && f[key]) {
              el.value = f[key];
              filled.push(fieldLabels[key]);
            }
          }
          if (extras && (f.reference || f.due || f.service_day)) {
            extras.open = true;
          }
          if (statusBox) {
            statusBox.hidden = false;
            if (!data.ok || data.warning) {
              statusBox.className = 'extract-banner alert warning';
              statusTitle.textContent = data.source_label || 'Hinweis beim Auslesen';
              statusDetail.textContent = data.warning || 'Bitte die Felder manuell prüfen und ergänzen.';
            } else if (filled.length) {
              statusBox.className = 'extract-banner alert success';
              statusTitle.textContent = data.source_label || 'Beleg ausgelesen — bitte kurz prüfen';
              const parts = [`Vorausgefüllt: ${filled.join(', ')}.`];
              if (f.category_reason) parts.push(f.category_reason + '.');
              statusDetail.textContent = parts.join(' ');
            } else {
              statusBox.className = 'extract-banner alert warning';
              statusTitle.textContent = 'Keine Felder automatisch erkannt';
              statusDetail.textContent = 'Die Datei wird beim Speichern trotzdem als Original angehängt.';
            }
            if (rawWrap && rawPre) {
              if (data.raw_text) {
                rawPre.textContent = data.raw_text;
                rawWrap.hidden = false;
              } else {
                rawPre.textContent = '';
                rawWrap.hidden = true;
              }
            }
          }
        } catch {
          if (!controller.signal.aborted && statusBox) {
            statusBox.hidden = false;
            statusBox.className = 'extract-banner alert warning';
            statusTitle.textContent = 'Automatisches Auslesen nicht verfügbar';
            statusDetail.textContent = 'Du kannst die Felder normal manuell eintragen und die Datei mitspeichern.';
          }
        }
      });
    }
  }
  // Format IBAN in 4-character blocks (e.g. DE00 1234 5678 0000 0000 00) and BIC uppercase.
  function formatIbanValue(raw) {
    const clean = String(raw || '').toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 34);
    return clean.replace(/(.{4})(?=.)/g, '$1 ');
  }

  function formatBicValue(raw) {
    return String(raw || '').toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 20);
  }

  function bindBankCodeInputs() {
    for (const el of document.querySelectorAll('[data-iban="1"], #id_sender_iban, #id_iban')) {
      if (el.value) el.value = formatIbanValue(el.value);
      const applyIban = () => {
        const before = el.value;
        const caret = el.selectionStart ?? before.length;
        const alnumBefore = before.slice(0, caret).replace(/[^A-Za-z0-9]/g, '').length;
        const formatted = formatIbanValue(before);
        if (formatted === before) return;
        el.value = formatted;
        let pos = 0;
        let seen = 0;
        while (pos < formatted.length && seen < alnumBefore) {
          if (/[A-Z0-9]/.test(formatted[pos])) seen += 1;
          pos += 1;
        }
        try { el.setSelectionRange(pos, pos); } catch {}
      };
      el.addEventListener('input', applyIban);
      el.addEventListener('blur', () => {
        const formatted = formatIbanValue(el.value);
        if (formatted !== el.value) {
          el.value = formatted;
          el.dispatchEvent(new Event('input', {bubbles: true}));
        }
      });
    }
    for (const el of document.querySelectorAll('[data-bic="1"], #id_sender_bic, #id_bic')) {
      if (el.value) el.value = formatBicValue(el.value);
      el.addEventListener('input', () => {
        const before = el.value;
        const caret = el.selectionStart ?? before.length;
        const alnumBefore = before.slice(0, caret).replace(/[^A-Za-z0-9]/g, '').length;
        const formatted = formatBicValue(before);
        if (formatted === before) return;
        el.value = formatted;
        try { el.setSelectionRange(alnumBefore, alnumBefore); } catch {}
      });
      el.addEventListener('blur', () => {
        const formatted = formatBicValue(el.value);
        if (formatted !== el.value) {
          el.value = formatted;
          el.dispatchEvent(new Event('input', {bubbles: true}));
        }
      });
    }
  }
  bindBankCodeInputs();

  const invForm = byId('invoice-form');
  if (invForm) {
    const customers = JSON.parse(byId('customers-data')?.textContent || '{}');
    const services = JSON.parse(byId('services-data')?.textContent || '[]');
    const vatStandard = invForm.dataset.vatStandard === '1';
    const custSelect = byId('id_customer');
    const nameInput = byId('id_recipient_name');
    const addrInput = byId('id_recipient_address');
    const banner = byId('credit-note-banner');
    const container = byId('invoice-lines');
    const liveTotal = byId('invoice-live-total');

    function parseGermanNumber(raw) {
      const v = parseLocaleNumber(raw, false);
      return Number.isFinite(v) && v > 0 ? v : 0;
    }

    function formatEur(cents) {
      return (cents / 100).toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' €';
    }

    function formatIsoDate(iso) {
      if (!iso || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return '';
      const [y, m, d] = iso.split('-');
      return `${d}.${m}.${y}`;
    }

    function updatePreview() {
      let netTotal = 0;
      let vatTotal = 0;
      const pvLines = byId('pv-lines');
      if (pvLines) pvLines.replaceChildren();

      let pos = 0;
      for (const row of container.querySelectorAll('.inv-line')) {
        const title = row.querySelector('[name=line_title]')?.value.trim() || '';
        const desc = row.querySelector('[name=line_desc]')?.value.trim() || '';
        const qtyRaw = row.querySelector('[name=line_qty]')?.value.trim() || '1';
        const unit = row.querySelector('[name=line_unit]')?.value.trim() || 'Einheit';
        const priceRaw = row.querySelector('[name=line_price]')?.value.trim() || '0';
        const qty = Math.round(parseGermanNumber(qtyRaw) * 100);
        const unitCents = Math.round(parseGermanNumber(priceRaw) * 100);
        const vat = vatStandard ? Number(row.querySelector('[name=line_vat]')?.value || '0') : 0;
        const net = Math.round((qty * unitCents) / 100);
        const vatCents = Math.round((net * vat) / 100);
        netTotal += net;
        vatTotal += vatCents;

        if (pvLines && (title || unitCents > 0)) {
          pos += 1;
          const tr = document.createElement('tr');
          const tdPos = document.createElement('td');
          tdPos.textContent = String(pos);
          const tdTitle = document.createElement('td');
          const b = document.createElement('b');
          b.textContent = title || 'Leistung …';
          tdTitle.append(b);
          if (desc) {
            const sm = document.createElement('small');
            sm.textContent = desc;
            tdTitle.append(sm);
          }
          const tdQty = document.createElement('td');
          tdQty.className = 'right';
          tdQty.textContent = `${qtyRaw} ${unit}`.trim();
          const tdUnit = document.createElement('td');
          tdUnit.className = 'right';
          tdUnit.textContent = formatEur(unitCents);
          tr.append(tdPos, tdTitle, tdQty, tdUnit);
          if (vatStandard) {
            const tdVat = document.createElement('td');
            tdVat.className = 'right';
            tdVat.textContent = `${vat} %`;
            tr.append(tdVat);
          }
          const tdAmt = document.createElement('td');
          tdAmt.className = 'right';
          const amtB = document.createElement('b');
          amtB.textContent = formatEur(vatStandard ? net : net + vatCents);
          tdAmt.append(amtB);
          tr.append(tdAmt);
          pvLines.append(tr);
        }
      }
      if (pvLines && !pos) {
        const tr = document.createElement('tr');
        const td = document.createElement('td');
        td.colSpan = vatStandard ? 6 : 5;
        td.textContent = 'Noch keine Position eingegeben …';
        td.className = 'paper-empty';
        tr.append(td);
        pvLines.append(tr);
      }

      const gross = netTotal + vatTotal;
      if (liveTotal) liveTotal.textContent = formatEur(gross);
      if (byId('pv-net')) byId('pv-net').textContent = formatEur(netTotal);
      if (byId('pv-vat')) byId('pv-vat').textContent = formatEur(vatTotal);
      if (byId('pv-gross')) byId('pv-gross').textContent = formatEur(gross);

      if (byId('pv-recipient')) byId('pv-recipient').textContent = nameInput?.value.trim() || 'Empfänger …';
      if (byId('pv-address')) byId('pv-address').textContent = addrInput?.value.trim() || '';
      if (byId('pv-issue')) byId('pv-issue').textContent = formatIsoDate(byId('id_issue_day')?.value) || '—';
      const dueStr = formatIsoDate(byId('id_due_day')?.value);
      if (byId('pv-due-row')) byId('pv-due-row').hidden = !dueStr;
      if (byId('pv-due')) byId('pv-due').textContent = dueStr;
      const svcStart = formatIsoDate(byId('id_service_day')?.value);
      const svcEnd = formatIsoDate(byId('id_service_end')?.value);
      const svcStr = svcStart ? (svcEnd && svcEnd !== svcStart ? `${svcStart} – ${svcEnd}` : svcStart) : '';
      if (byId('pv-service-row')) byId('pv-service-row').hidden = !svcStr;
      if (byId('pv-service')) byId('pv-service').textContent = svcStr;

      const setOptText = (id, srcId) => {
        const el = byId(id);
        const txt = byId(srcId)?.value.trim() || '';
        if (el) {
          el.textContent = txt;
          el.hidden = !txt;
        }
      };
      setOptText('pv-intro', 'id_intro_text');
      setOptText('pv-vatnote', 'id_vat_note');
      setOptText('pv-outro', 'id_outro_text');

      // Sync editable sender / Leistende(r) & structured bank fields into live A4 preview
      const sVal = id => byId(id)?.value.trim() || '';
      const sBrand = sVal('id_sender_business_name');
      const sOwner = sVal('id_sender_owner');
      const sStreet = sVal('id_sender_street');
      const sCity = [sVal('id_sender_postal_code'), sVal('id_sender_city')].filter(Boolean).join(' ');
      const sEmail = sVal('id_sender_email');
      const sPhone = sVal('id_sender_phone');
      const sTax = sVal('id_sender_tax_number');
      const sHolderExplicit = sVal('id_sender_account_holder');
      const sHolder = sHolderExplicit || sOwner || sBrand;
      const sBankName = sVal('id_sender_bank_name');
      const sIban = formatIbanValue(sVal('id_sender_iban'));
      const sBic = formatBicValue(sVal('id_sender_bic'));
      const hasBank = Boolean(sHolderExplicit || sBankName || sIban || sBic);

      if (byId('pv-brand')) byId('pv-brand').textContent = sBrand || 'Betrieb';
      if (byId('pv-owner')) byId('pv-owner').textContent = sOwner;
      const senderLines = byId('pv-sender-lines');
      if (senderLines) {
        senderLines.replaceChildren();
        for (const txt of [sStreet, sCity, sEmail, sPhone].filter(Boolean)) {
          const d = document.createElement('div');
          d.textContent = txt;
          senderLines.append(d);
        }
      }
      if (byId('pv-return')) {
        byId('pv-return').textContent = [sBrand, sOwner, sStreet, sCity].filter(Boolean).join(' · ');
      }
      if (byId('pv-taxnum-row')) byId('pv-taxnum-row').hidden = !sTax;
      if (byId('pv-taxnum')) byId('pv-taxnum').textContent = sTax;
      if (byId('pv-bank-box')) byId('pv-bank-box').hidden = !hasBank;
      if (byId('pv-bank-holder-row')) byId('pv-bank-holder-row').hidden = !sHolder;
      if (byId('pv-bank-holder')) byId('pv-bank-holder').textContent = sHolder;
      if (byId('pv-bank-name-row')) byId('pv-bank-name-row').hidden = !sBankName;
      if (byId('pv-bank-name')) byId('pv-bank-name').textContent = sBankName;
      if (byId('pv-bank-iban-row')) byId('pv-bank-iban-row').hidden = !sIban;
      if (byId('pv-bank-iban')) byId('pv-bank-iban').textContent = sIban;
      if (byId('pv-bank-bic-row')) byId('pv-bank-bic-row').hidden = !sBic;
      if (byId('pv-bank-bic')) byId('pv-bank-bic').textContent = sBic;
    }

    function addLine(preset = {}) {
      const first = container.querySelector('.inv-line');
      if (!first) return;
      const clone = first.cloneNode(true);
      clone.querySelector('[name=line_title]').value = preset.title || '';
      clone.querySelector('[name=line_desc]').value = preset.desc || '';
      clone.querySelector('[name=line_qty]').value = preset.qty || '1';
      clone.querySelector('[name=line_unit]').value = preset.unit || 'Einheit';
      clone.querySelector('[name=line_price]').value = preset.price || '';
      const vatEl = clone.querySelector('[name=line_vat]');
      if (vatEl && preset.vat !== undefined) vatEl.value = String(preset.vat);
      container.append(clone);
      updatePreview();
    }

    if (custSelect) {
      const syncCustomer = (fillFields) => {
        const c = customers[custSelect.value];
        if (banner) banner.hidden = !(c && c.billing_mode === 'credit_note');
        if (c && fillFields) {
          if (nameInput) nameInput.value = c.name;
          if (addrInput) addrInput.value = c.address;
        }
        updatePreview();
      };
      custSelect.onchange = () => syncCustomer(true);
      syncCustomer(false);
    }

    const svcPicker = byId('service-picker');
    if (svcPicker) {
      svcPicker.onchange = () => {
        if (svcPicker.value === '') return;
        const s = services[Number(svcPicker.value)];
        if (s) {
          const rows = container.querySelectorAll('.inv-line');
          const last = rows[rows.length - 1];
          if (last && !last.querySelector('[name=line_title]').value.trim()) {
            last.querySelector('[name=line_title]').value = s.title;
            last.querySelector('[name=line_desc]').value = s.desc || '';
            last.querySelector('[name=line_unit]').value = s.unit || 'Einheit';
            last.querySelector('[name=line_price]').value = s.price;
            const vatEl = last.querySelector('[name=line_vat]');
            if (vatEl) vatEl.value = String(s.vat || 0);
            updatePreview();
          } else {
            addLine(s);
          }
        }
        svcPicker.value = '';
      };
    }

    byId('add-line')?.addEventListener('click', () => addLine());
    container.addEventListener('click', event => {
      const btn = event.target.closest('.remove-line');
      if (btn && container.querySelectorAll('.inv-line').length > 1) {
        btn.closest('.inv-line').remove();
        updatePreview();
      }
    });
    invForm.addEventListener('input', event => {
      if (event.target instanceof HTMLInputElement && event.target.name?.startsWith('sender_')) {
        const fb = byId('sender-save-feedback');
        if (fb) fb.hidden = true;
      }
      updatePreview();
    });
    invForm.addEventListener('change', updatePreview);

    const saveSenderBtn = byId('save-sender-now');
    const saveFeedback = byId('sender-save-feedback');
    const saveFeedbackText = byId('sender-save-feedback-text');
    async function saveSenderNow() {
      if (!saveSenderBtn || saveSenderBtn.disabled) return;
      saveSenderBtn.disabled = true;
      const origNodes = Array.from(saveSenderBtn.childNodes);
      saveSenderBtn.textContent = 'Speichert …';
      try {
        const fd = new FormData(invForm);
        fd.set('submit_action', 'save_sender');
        const response = await fetch(invForm.action || window.location.href, {
          method: 'POST',
          headers: {
            'X-Requested-With': 'XMLHttpRequest',
            'Accept': 'application/json',
          },
          body: fd,
        });
        const data = await response.json().catch(() => null);
        if (!response.ok || !data || !data.ok) {
          throw new Error(data?.message || 'Absender- und Bankdaten konnten nicht gespeichert werden.');
        }
        if (data.sender && typeof data.sender === 'object') {
          for (const [key, val] of Object.entries(data.sender)) {
            const el = byId(`id_sender_${key}`);
            if (el && typeof val === 'string') {
              el.value = key === 'iban' ? formatIbanValue(val) : key === 'bic' ? formatBicValue(val) : val;
            }
          }
        }
        updatePreview();
        if (saveFeedback && saveFeedbackText) {
          saveFeedback.className = 'alert success sender-feedback';
          saveFeedbackText.textContent = data.message || 'Absender- und Bankdaten als neuen Standard gespeichert.';
          saveFeedback.hidden = false;
        }
      } catch (err) {
        if (saveFeedback && saveFeedbackText) {
          saveFeedback.className = 'alert error sender-feedback';
          saveFeedbackText.textContent = err?.message || 'Speichern fehlgeschlagen. Bitte erneut versuchen.';
          saveFeedback.hidden = false;
        }
      } finally {
        saveSenderBtn.replaceChildren(...origNodes);
        saveSenderBtn.disabled = false;
      }
    }

    if (saveSenderBtn) {
      saveSenderBtn.addEventListener('click', event => {
        event.preventDefault();
        saveSenderNow();
      });
    }

    // Prevent Enter inside recipient/line inputs from triggering save_sender (first submit button in DOM).
    invForm.addEventListener('keydown', event => {
      if (event.key !== 'Enter') return;
      const target = event.target;
      if (!(target instanceof HTMLInputElement)) return;
      if (target.type === 'submit' || target.type === 'button' || target.type === 'checkbox') return;
      if (target.name?.startsWith('sender_') && saveSenderBtn) {
        event.preventDefault();
        saveSenderNow();
      } else {
        const draftBtn = invForm.querySelector('button[name="submit_action"][value="draft"]');
        if (draftBtn) {
          event.preventDefault();
          if (typeof invForm.requestSubmit === 'function') invForm.requestSubmit(draftBtn);
          else draftBtn.click();
        }
      }
    });

    updatePreview();
  }
  const taxCalc = byId('tax-calc');
  if (taxCalc) {
    const t = JSON.parse(byId('tax-tariff-data').textContent);
    const fmtEur = c => (c < 0 ? '−' : '') + (Math.abs(c) / 100).toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' €';
    const parseEurCents = (id, allowSigned = false) => {
      const raw = (byId(id)?.value || '').trim();
      if (!raw) return null;
      const num = parseLocaleNumber(raw, allowSigned);
      if (!Number.isFinite(num) || (!allowSigned && num < 0)) return 0;
      return Math.round(num * 100);
    };

    const estGrundtarif = zveEur => {
      const x = Math.max(0, Math.floor(zveEur));
      if (x <= t.gfb) return 0;
      let v = 0;
      if (x <= t.z2_max) {
        const y = (x - t.gfb) / 10000;
        v = (t.z2_a * y + t.z2_b) * y;
      } else if (x <= t.z3_max) {
        const z = (x - t.z2_max) / 10000;
        v = (t.z3_a * z + t.z3_b) * z + t.z3_c;
      } else if (x <= t.z4_max) {
        v = 0.42 * x - t.z4_sub;
      } else {
        v = 0.45 * x - t.z5_sub;
      }
      return Math.floor(v);
    };

    const estEur = (zveEur, progEur, splitting) => {
      const zve = Math.max(0, Math.floor(zveEur));
      const prog = Math.max(0, Math.floor(progEur));
      if (zve <= 0) return 0;
      if (prog === 0) return splitting ? 2 * estGrundtarif(Math.floor(zve / 2)) : estGrundtarif(zve);
      const base = zve + prog;
      const baseTax = splitting ? 2 * estGrundtarif(Math.floor(base / 2)) : estGrundtarif(base);
      return baseTax <= 0 ? 0 : Math.floor((zve * baseTax) / base);
    };

    const solzCents = (estAmountEur, splitting) => {
      const limit = t.solz_free * (splitting ? 2 : 1);
      if (estAmountEur <= limit) return 0;
      return Math.floor(Math.min(estAmountEur * 0.055, (estAmountEur - limit) * 0.119) * 100);
    };

    const kistCents = (estAmountEur, rate) => (!rate || estAmountEur <= 0 ? 0 : Math.floor(estAmountEur * rate));

    const calcPerson = (wage, work, profit, ded, prog, kist, paid) => {
      const netWage = wage > 0 ? wage - Math.min(wage, Math.max(work, 123000)) : 0;
      const sumInc = netWage + profit;
      const effDed = sumInc > 0 ? Math.max(ded, 3600) : 0;
      const zveCents = Math.max(0, sumInc - effDed);
      const est = estEur(Math.floor(zveCents / 100), Math.floor(prog / 100), false);
      const estC = est * 100;
      const solz = solzCents(est, false);
      const kistC = kistCents(est, kist);
      return {zveCents, estC, solz, kistC, total: estC + solz + kistC, paid, netWage};
    };

    const run = (profit, inp) => {
      const ownerB = inp.married && inp.owner === 'b';
      const a = calcPerson(inp.aWage, inp.aWork, ownerB ? 0 : profit, inp.aDed, inp.aProg, inp.aKist, inp.aTax);
      const b = inp.married ? calcPerson(inp.bWage, inp.bWork, ownerB ? profit : 0, inp.bDed, inp.bProg, inp.bKist, inp.bTax) : null;
      const paid = a.paid + (b ? b.paid : 0);
      const singleEst = a.estC + (b ? b.estC : 0);
      const singleExtra = a.solz + a.kistC + (b ? b.solz + b.kistC : 0);
      const singleTotal = singleEst + singleExtra;
      const single = {
        a, b, est: singleEst, extra: singleExtra, total: singleTotal,
        paid: paid + inp.prepay, balance: singleTotal - paid - inp.prepay,
      };
      let joint = null;
      if (inp.married) {
        const jInc = a.netWage + profit + b.netWage;
        const jDed = jInc > 0 ? Math.max(inp.aDed + inp.bDed, 7200) : 0;
        const jZve = Math.max(0, jInc - jDed);
        const jEst = estEur(Math.floor(jZve / 100), Math.floor((inp.aProg + inp.bProg) / 100), true);
        const jSolz = solzCents(jEst, true);
        const jKist = inp.aKist === inp.bKist
          ? kistCents(jEst, inp.aKist)
          : kistCents(Math.floor(jEst / 2), inp.aKist) + kistCents(jEst - Math.floor(jEst / 2), inp.bKist);
        const jTotal = jEst * 100 + jSolz + jKist;
        joint = {
          zve: jZve, est: jEst * 100, extra: jSolz + jKist, total: jTotal,
          paid: paid + inp.prepay, balance: jTotal - paid - inp.prepay,
        };
      }
      return {single, joint};
    };

    const setBalance = (prefix, bal, reserve) => {
      const lbl = byId(`${prefix}-bal-label`);
      const el = byId(`${prefix}-bal`);
      const hint = byId(`${prefix}-reserve-hint`);
      el.classList.toggle('plus', bal <= 0);
      el.classList.toggle('attention', bal > 0);
      if (bal > 0) {
        lbl.textContent = 'Voraussichtliche Nachzahlung';
        el.textContent = fmtEur(bal);
      } else if (bal < 0) {
        lbl.textContent = 'Voraussichtliche Erstattung';
        el.textContent = fmtEur(Math.abs(bal));
      } else {
        lbl.textContent = 'Ausgeglichen';
        el.textContent = fmtEur(0);
      }
      if (bal > 0 && reserve > 0) {
        hint.hidden = false;
        hint.textContent = `Nach ${fmtEur(reserve)} eigener Rücklage bleiben ${fmtEur(Math.max(0, bal - reserve))} Sparbedarf.`;
      } else {
        hint.hidden = true;
      }
    };

    const recompute = () => {
      const married = byId('tc-married').checked;
      const owner = married && byId('tc-owner')?.value === 'b' ? 'b' : 'a';
      byId('tc-matrix').classList.toggle('single-only', !married);
      byId('tc-joint-card').hidden = !married;
      if (byId('tc-owner-wrap')) byId('tc-owner-wrap').hidden = !married;
      if (byId('tc-badge-a')) byId('tc-badge-a').hidden = owner === 'b';
      if (byId('tc-badge-b')) byId('tc-badge-b').hidden = owner !== 'b';

      const override = parseEurCents('tc-profit-override', true);
      const profit = override !== null ? override : t.euer_profit_cents;
      const inp = {
        married,
        owner,
        aWage: parseEurCents('tc-a-wage') || 0,
        aTax: parseEurCents('tc-a-tax') || 0,
        aDed: parseEurCents('tc-a-ded') || 0,
        aWork: parseEurCents('tc-a-work') || 0,
        aProg: parseEurCents('tc-a-prog') || 0,
        aKist: Number(byId('tc-a-kist')?.value || '0'),
        bWage: parseEurCents('tc-b-wage') || 0,
        bTax: parseEurCents('tc-b-tax') || 0,
        bDed: parseEurCents('tc-b-ded') || 0,
        bWork: parseEurCents('tc-b-work') || 0,
        bProg: parseEurCents('tc-b-prog') || 0,
        bKist: Number(byId('tc-b-kist')?.value || '0'),
        prepay: parseEurCents('tc-prepay') || 0,
        reserve: parseEurCents('tc-reserve') || 0,
      };
      const cur = run(profit, inp);
      const base = run(0, inp);

      // Single card
      byId('tc-single-zve').textContent = cur.single.b
        ? `${fmtEur(cur.single.a.zveCents)} / ${fmtEur(cur.single.b.zveCents)}`
        : fmtEur(cur.single.a.zveCents);
      byId('tc-single-est').textContent = fmtEur(cur.single.est);
      byId('tc-single-extra').textContent = fmtEur(cur.single.extra);
      byId('tc-single-total').textContent = fmtEur(cur.single.total);
      byId('tc-single-paid').textContent = fmtEur(cur.single.paid);
      setBalance('tc-single', cur.single.balance, inp.reserve);

      let bestCur = cur.single;
      let bestBase = base.single;
      const banner = byId('tc-rec-banner');
      const recText = byId('tc-rec-text');
      byId('tc-joint-card').classList.remove('winner');
      byId('tc-single-card').classList.remove('winner');
      byId('tc-joint-badge').hidden = true;
      byId('tc-single-badge').hidden = true;
      banner.classList.remove('warning');

      if (married && cur.joint) {
        byId('tc-joint-zve').textContent = fmtEur(cur.joint.zve);
        byId('tc-joint-est').textContent = fmtEur(cur.joint.est);
        byId('tc-joint-extra').textContent = fmtEur(cur.joint.extra);
        byId('tc-joint-total').textContent = fmtEur(cur.joint.total);
        byId('tc-joint-paid').textContent = fmtEur(cur.joint.paid);
        setBalance('tc-joint', cur.joint.balance, inp.reserve);

        const diff = cur.single.total - cur.joint.total;
        if (diff > 0) {
          bestCur = cur.joint;
          bestBase = base.joint;
          byId('tc-joint-card').classList.add('winner');
          byId('tc-joint-badge').hidden = false;
          recText.textContent = `Zusammenveranlagung (Splitting) ist voraussichtlich um ${fmtEur(diff)} günstiger als die Einzelveranlagung.`;
        } else if (diff < 0) {
          byId('tc-single-card').classList.add('winner');
          byId('tc-single-badge').hidden = false;
          banner.classList.add('warning');
          recText.textContent = `Einzelveranlagung ist voraussichtlich um ${fmtEur(-diff)} günstiger (z. B. durch Progressionsvorbehalt).`;
        } else {
          bestCur = cur.joint;
          bestBase = base.joint;
          recText.textContent = 'Einzel- und Zusammenveranlagung ergeben aktuell denselben Steuerbetrag.';
        }
      } else {
        byId('tc-single-card').classList.add('winner');
        recText.textContent = `Einzelveranlagung aktiv — Berechnung mit EÜR-Gewinn ${fmtEur(profit)}.`;
      }

      const delta = bestCur.total - bestBase.total;
      const pct = profit > 0 ? ((delta * 100) / profit).toFixed(1).replace('.', ',') : '0,0';
      byId('tc-biz-badge').textContent = override !== null ? 'Szenario-Wert' : `Live aus EÜR ${t.year}`;
      byId('tc-biz-profit').textContent = fmtEur(profit);
      byId('tc-biz-delta').textContent = fmtEur(delta);
      byId('tc-biz-pct').textContent = `${pct} %`;
    };

    taxCalc.addEventListener('input', recompute);
    taxCalc.addEventListener('change', recompute);
    byId('tc-reset').onclick = () => {
      for (const el of taxCalc.querySelectorAll('input[type=text]')) el.value = '';
      if (byId('tc-a-kist')) byId('tc-a-kist').value = '0';
      if (byId('tc-b-kist')) byId('tc-b-kist').value = '0';
      if (byId('tc-owner')) byId('tc-owner').value = 'a';
      recompute();
    };
    recompute();
  }

  // Format Euro amount fields with German thousand separators (e.g. 50000 -> 50.000,00) on blur.
  document.addEventListener('blur', event => {
    const el = event.target;
    if (!(el instanceof HTMLInputElement)) return;
    if (el.getAttribute('inputmode') !== 'decimal' || el.name === 'line_qty') return;
    const raw = el.value.trim().replace(/\s+/g, '');
    if (!raw) return;
    const neg = raw.startsWith('-');
    const body = raw.replace(/^[+-]/, '');
    let normalized = body;
    if (/^\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?$/.test(body) || /^\d+(?:,\d{1,2})?$/.test(body)) {
      normalized = body.replace(/\./g, '').replace(',', '.');
    } else if (!/^\d+(?:\.\d{1,2})?$/.test(body)) {
      return;
    }
    const num = Number(normalized);
    if (!Number.isFinite(num)) return;
    const formatted = num.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2});
    const nextVal = (neg && num > 0 ? '-' : '') + formatted;
    if (el.value !== nextVal) {
      el.value = nextVal;
      el.dispatchEvent(new Event('input', {bubbles: true}));
    }
  }, true);
})();
