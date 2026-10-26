/* Local preview only. Documents are text; only fixed, identity-scoped routes become URLs. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const uuid = value => typeof value === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
  const sha = value => typeof value === 'string' && /^[0-9a-f]{64}$/.test(value);
  const text = (node, value) => { if (node && node.textContent !== String(value)) node.textContent = String(value); };
  const el = (tag, value, className) => {
    const node = document.createElement(tag);
    if (value !== undefined) text(node, value);
    if (className) node.className = className;
    return node;
  };
  const headerFields = [['vendor_name','Vendor'],['document_number','Document number'],['document_date','Document date'],['currency','Currency'],['printed_subtotal','Printed subtotal'],['printed_tax','Printed tax'],['printed_total','Printed total']];
  const rowFields = [['description','Description'],['quantity','Quantity'],['unit_price','Unit price'],['printed_line_total','Printed line total']];
  const stable = value => JSON.stringify(value, (key, item) => item && typeof item === 'object' && !Array.isArray(item) ? Object.fromEntries(Object.keys(item).sort().map(k => [k,item[k]])) : item);
  let nonce = '';
  let profiles = new Set();

  async function api(path, options = {}) {
    const headers = {...(options.headers || {})};
    if (options.method === 'POST') headers['X-Workbench-Nonce'] = nonce;
    const response = await fetch(path, {...options, headers, mode:'same-origin', credentials:'same-origin', cache:'no-store', redirect:'error'});
    let body;
    try { body = await response.json(); } catch (_) { throw new Error('The local service returned an unreadable response. Refresh inspection to try again.'); }
    if (!response.ok) {
      let message = `${body.code || 'request_failed'}: ${body.message || 'Operation did not complete.'}`;
      if (body.limit_name) message += ` Bound ${body.limit_name}: ${body.observed_value} observed / ${body.configured_limit} configured.`;
      throw new Error(message);
    }
    return body;
  }
  function error(message) { text($('action-error'), message); $('action-error').hidden = !message; }
  function pair(list, label, value) { list.append(el('dt',label),el('dd',value === null || value === undefined ? 'Unknown' : value)); }
  async function bootstrap() {
    const report = await api('/api/capabilities');
    if (typeof report.session_nonce !== 'string' || !report.session_nonce) throw new Error('A local write session is unavailable.');
    nonce = report.session_nonce;
    profiles = new Set(report.profiles.filter(p => (p.mode === 'rules' || (p.mode === 'model' && report.llm_enabled)) && report.native.installed).map(p => p.profile_id));
    return report;
  }

  async function index() {
    $('open-form').addEventListener('submit', event => {
      event.preventDefault();
      const id = $('open-document').value.trim();
      if (!uuid(id)) { error('Enter a valid document ID.'); return; }
      window.location.assign(`/documents/${id}`);
    });
    $('upload-form').addEventListener('submit', async event => {
      event.preventDefault(); error('');
      const file = $('upload-file').files[0];
      if (!file || !nonce) return;
      $('upload-button').disabled = true;
      text($('upload-status'),'Checking the container and retaining the original…');
      try {
        const body = new FormData(); body.append('file',file);
        const received = await api('/api/documents',{method:'POST',body});
        const id = received.document?.document_id;
        if (received.state !== 'received' || !uuid(id)) throw new Error('The service did not return a received document identity.');
        window.location.assign(`/documents/${id}`);
      } catch (failure) {
        error(failure.message); text($('upload-status'),'Document was not accepted. Inspect the error before trying again.');
        $('upload-button').disabled = false;
      }
    });
    try {
      await bootstrap(); $('upload-button').disabled = false;
      text($('upload-status'),'Ready to receive an original. Processing is a separate action.');
    } catch (failure) { error(failure.message); text($('upload-status'),'Local session unavailable. Refresh the page to reconnect.'); }
  }

  async function workspace() {
    const doc = document.body.dataset.documentId;
    const pageCount = Number(document.body.dataset.pageCount);
    if (!uuid(doc) || !Number.isInteger(pageCount) || pageCount < 1 || pageCount > 10) return;
    let selected = document.body.dataset.attemptId;
    let snapshot = null;
    let epoch = 0, evidenceEpoch = 0, imageEpoch = 0;
    let pollTimer = null, pollAbort = null, referenceAbort = null;
    let selectedPage = 1, currentEvidence = null, imageReady = false, pageKey = '';
    let extractionKey = document.body.dataset.extractionId;
    let writing = false;
    let historyKey = '';
    const image = $('source-image');
    const overlay = $('evidence-overlay');
    const viewport = $('source-viewport');

    function stopPoll() { clearTimeout(pollTimer); pollTimer = null; if (pollAbort) pollAbort.abort(); }
    function controls() {
      const focused = document.activeElement;
      const active = snapshot && ['created','running'].includes(snapshot.attempt.state);
      const available = nonce && profiles.has($('profile-select').value) && !writing && !active && !(selected && !snapshot);
      $('process-button').disabled = !available;
      $('retry-button').disabled = !available || !snapshot || !['failed','interrupted'].includes(snapshot.attempt.state);
      $('previous-page').disabled = selectedPage <= 1;
      $('next-page').disabled = selectedPage >= pageCount;
      if ((focused === $('next-page') && $('next-page').disabled) ||
          (focused === $('previous-page') && $('previous-page').disabled)) $('page-select').focus({preventScroll:true});
    }
    function clearEvidence(message) {
      evidenceEpoch++;
      if (referenceAbort) referenceAbort.abort();
      currentEvidence = null; overlay.replaceChildren(); $('evidence-detail-list').replaceChildren(); $('return-to-field').disabled = true;
      document.querySelectorAll('[data-reference]').forEach(button => button.setAttribute('aria-pressed','false'));
      text($('selection-status'),message || 'Select a field’s source button to locate its evidence.');
    }
    function placeholder(message) {
      imageReady = false; $('source-canvas').hidden = true; $('preview-placeholder').hidden = false;
      text($('preview-placeholder'),message); overlay.replaceChildren();
    }
    function drawEvidence() {
      overlay.replaceChildren();
      if (!currentEvidence || !imageReady || currentEvidence.result.reference.attempt_id !== selected || currentEvidence.result.reference.page_number !== selectedPage) return;
      const box = currentEvidence.result.canonical_bbox;
      const values = [box.x0,box.y0,box.x1,box.y1];
      if (!values.every(Number.isFinite) || values.some(v => v < 0 || v > 1) || box.x0 >= box.x1 || box.y0 >= box.y1) {
        text($('selection-status'),'Evidence geometry is unavailable; no highlight was drawn.'); return;
      }
      const rect = document.createElementNS('http://www.w3.org/2000/svg','rect');
      for (const [key,value] of Object.entries({x:box.x0,y:box.y0,width:box.x1-box.x0,height:box.y1-box.y0})) rect.setAttribute(key,String(value));
      overlay.append(rect);
      const bounds = rect.getBoundingClientRect(), frame = viewport.getBoundingClientRect();
      if (bounds.top < frame.top || bounds.bottom > frame.bottom) viewport.scrollTop += bounds.top-frame.top-viewport.clientHeight/2+bounds.height/2;
      if (bounds.left < frame.left || bounds.right > frame.right) viewport.scrollLeft += bounds.left-frame.left-viewport.clientWidth/2+bounds.width/2;
    }
    function loadPage(force = false) {
      const page = snapshot?.pages.find(item => item.page_number === selectedPage);
      const key = stable([selected,selectedPage,page?.state,page?.source_artifact_ids]);
      text($('page-indicator'),`Page ${selectedPage} / ${pageCount}`); $('page-select').value = String(selectedPage);
      text($('page-status'),`Page ${selectedPage} · ${page?.state || 'not processed'}${page?.method ? ' · '+page.method : ''}${page?.error ? ' · '+page.error.code : ''}`);
      controls();
      if (!force && key === pageKey) return;
      pageKey = key;
      const token = ++imageEpoch;
      placeholder(page?.geometry ? 'Loading the verified source preview…' : 'No processed preview is available for this page.');
      if (!uuid(selected) || !page?.geometry) return;
      const geometry = page.geometry;
      image.onload = () => {
        if (token !== imageEpoch) return;
        if (image.naturalWidth !== geometry.bitmap_width || image.naturalHeight !== geometry.bitmap_height) {
          placeholder('Preview dimensions do not match the recorded page. No highlight is shown.'); return;
        }
        imageReady = true; $('source-canvas').hidden = false; $('preview-placeholder').hidden = true;
        drawEvidence();
      };
      image.onerror = () => { if (token === imageEpoch) placeholder('Source preview unavailable. Page diagnostics remain visible below.'); };
      image.alt = `Rendered source page ${selectedPage}. Selected evidence is also described below the image.`;
      image.src = `/api/attempts/${selected}/pages/${selectedPage}/preview`;
    }
    function changePage(page, preserveEvidence = false) {
      if (!Number.isInteger(page) || page < 1 || page > pageCount) return;
      selectedPage = page;
      if (!preserveEvidence) clearEvidence(snapshot && isComplete(snapshot) ? `Page ${page} selected. Choose a field’s source button to highlight evidence.` : `Page ${page} selected. No complete proposal is available.`);
      loadPage();
    }
    function fieldCard(role,label,field,lookup) {
      const card = el('article',undefined,'field-card'); card.dataset.field = role;
      const heading = el('div',undefined,'field-heading');
      heading.append(el('h3',label),el('span',field.status,'status-pill'));
      card.append(heading,el('p',field.value === null ? 'No value proposed' : field.value,'field-value'));
      const details = el('details'), list = el('dl'); details.append(el('summary','Source text & normalization'));
      pair(list,'Raw source text',field.raw_text === null ? 'No source text' : field.raw_text);
      pair(list,'Normalization rule',field.normalization_rule === null ? 'None recorded' : field.normalization_rule);
      details.append(list); card.append(details);
      card.append(evidenceActions(field.evidence,label,lookup)); return card;
    }
    function evidenceActions(references,label,lookup) {
      const actions = el('div',undefined,'evidence-actions');
      references.forEach((reference,index) => {
        const key = lookup.get(stable(reference));
        const button = el('button',`Source ${index+1} · Page ${reference.page_number}`,'evidence-button');
        button.type = 'button'; button.dataset.fieldLabel = label;
        button.setAttribute('aria-label',`Show source: ${label}, reference ${index+1}, page ${reference.page_number}`);
        button.setAttribute('aria-pressed','false');
        if (sha(key)) button.dataset.reference = key; else button.disabled = true;
        actions.append(button);
      });
      if (!references.length) actions.append(el('span','No evidence available','hint'));
      return actions;
    }
    function isComplete(result) {
      return result.attempt.state === 'succeeded' && result.candidate?.processing_outcome === 'complete' &&
        result.pages.length === pageCount && result.pages.every(p => p.state === 'observed') && result.units.length > 0 &&
        result.units.every(u => u.state === 'mapped') && result.proposal_only === true && result.approval_available === false;
    }
    function renderProposal(result,complete,outcome) {
      const key = complete ? result.candidate.extraction_id : `none:${outcome}`;
      if (key === extractionKey) return;
      extractionKey = key;
      $('proposal-fields').replaceChildren(); $('findings').replaceChildren();
      if (!complete) {
        const message = outcome === 'Processing' ? 'The proposal appears only after all required pages and units complete.' :
          result.attempt.reason?.code === 'unclassifiable_document' ? 'No fields were proposed. This attempt could not identify a supported invoice or quotation; receipts remain outside the current Extract scope.' :
          'Incomplete work is diagnostic only. No complete proposal is available.';
        $('proposal-fields').append(el('p',message,'empty-state'));
        $('findings').append(el('li',outcome === 'Processing' ? 'Field findings appear after a complete proposal.' : 'No field findings exist because no complete candidate was produced. Review the attempt outcome above.')); return;
      }
      const candidate = result.candidate;
      const lookup = new Map(Object.entries(result.evidence_references).map(([key,ref]) => [stable(ref),key]));
      const classification = el('div',undefined,'classification');
      classification.append(el('strong',`Document type: ${candidate.document_type}`),evidenceActions(candidate.document_type_evidence,'Document type',lookup));
      $('proposal-fields').append(classification);
      const headers = el('div',undefined,'header-fields');
      headerFields.forEach(([role,label]) => headers.append(fieldCard(role,label,candidate[role],lookup)));
      $('proposal-fields').append(headers,el('h3','Line items · source order','rows-title'));
      candidate.line_items.forEach(row => {
        const section = el('section',undefined,'row-card');
        section.append(el('h4',`Row ${row.source_order+1} · Page ${row.page_numbers.join(', ')}`));
        const details = el('details'); details.append(el('summary','Row identity'),el('p',row.row_id,'mono')); section.append(details);
        rowFields.forEach(([role,label]) => section.append(fieldCard(role,label,row[role],lookup)));
        $('proposal-fields').append(section);
      });
      if (!candidate.line_items.length) $('proposal-fields').append(el('p','No line items proposed.','empty-state'));
      candidate.findings.forEach(finding => $('findings').append(el('li',`${finding.severity} · ${finding.code} — ${finding.explanation}`)));
      if (!candidate.findings.length) $('findings').append(el('li','No field findings recorded. This does not establish correctness.'));
    }
    function renderSnapshot(result) {
      const complete = isComplete(result), active = ['created','running'].includes(result.attempt.state);
      const outcome = complete ? 'Complete proposal' : active ? 'Processing' : 'Incomplete';
      text($('outcome-label'),outcome);
      const observed = result.pages.filter(p => p.state === 'observed').length;
      let status = complete ? 'All required pages and units completed. Field correctness has not been validated.' : active ? `${observed} / ${pageCount} pages observed. Processing is active.` : 'Required work did not complete. No complete proposal is available.';
      if (active && observed === pageCount && result.attempt.version_manifest.identities.some(v => v.component === 'model')) status = 'All pages read. The local model is extracting fields; this can take several minutes.';
      if (result.attempt.reason?.code === 'unclassifiable_document') status = 'unclassifiable_document: The upload was accepted, but this attempt could not identify a supported invoice or quotation. No extraction proposal was made.';
      else if (result.attempt.reason) status += ` ${result.attempt.reason.code}: ${result.attempt.reason.message}`;
      if (result.attempt.reason?.code === 'model_incompatible') status += ' The local model failed compatibility checks. Check the installed Ollama version and model against the selected configuration, then restart the local app after correcting it. No extraction proposal was published.';
      if (result.execution_error) status += ` Execution outcome needs inspection: ${result.execution_error.code}.`;
      text($('attempt-status'),status);
      const progress = [];
      for (let number=1;number<=pageCount;number++) {
        const page = result.pages.find(p => p.page_number === number);
        progress.push(`Page ${number} · ${page?.state || 'not processed'}${page?.method ? ' · '+page.method : ''}${page?.error ? ' · '+page.error.code : ''}`);
      }
      const progressKey = progress.join('|');
      if ($('page-progress').dataset.progress !== progressKey) {
        $('page-progress').replaceChildren(...progress.map(message => el('li',message))); $('page-progress').dataset.progress = progressKey;
      }
      const details = $('attempt-details'); details.replaceChildren();
      pair(details,'Attempt ID',result.attempt.attempt_id); pair(details,'Profile',result.attempt.profile_id);
      pair(details,'Configuration SHA-256',result.attempt.configuration_sha256);
      pair(details,'Pipeline identity',result.attempt.version_manifest.pipeline_id);
      const model = result.attempt.version_manifest.identities.find(v => v.component === 'model');
      if (model) {
        pair(details,'Local model',model.version);
        pair(details,'Model call attempts',(result.model_calls || []).length);
        (result.model_calls || []).forEach(call => pair(details,`Call ${call.call_number}`,`${call.error?.code || 'completed'} · input tokens ${call.usage.input_tokens ?? 'unknown'} · output tokens ${call.usage.output_tokens ?? 'unknown'}`));
      }
      pair(details,'Document type',complete ? result.candidate.document_type : 'Not established');
      pair(details,'Candidate ID',complete ? result.candidate.extraction_id : 'None');
      pair(details,'Trace/artifact identities',result.artifact_ids.join('\n') || 'None recorded');
      renderProposal(result,complete,outcome); controls(); loadPage();
    }
    async function inspect(myEpoch) {
      if (!uuid(selected)) return;
      pollAbort = new AbortController();
      try {
        const result = await api(`/api/attempts/${selected}`,{signal:pollAbort.signal});
        if (myEpoch !== epoch) return;
        if (result.attempt.attempt_id !== selected || result.attempt.document_id !== doc) throw new Error('The inspection identity did not match the selected attempt.');
        snapshot = result; renderSnapshot(result);
        const option = Array.from($('attempt-select').options).find(item => item.value === selected);
        if (option) { const index = Array.from($('attempt-select').options).indexOf(option); text(option,`${index} · ${result.attempt.state} · ${selected}`); }
        if (['created','running'].includes(result.attempt.state) && !result.execution_error) pollTimer = setTimeout(() => inspect(myEpoch),1000);
      } catch (failure) {
        if (myEpoch !== epoch || failure.name === 'AbortError') return;
        error(`${failure.message} Use Refresh inspection to retry reading. No processing retry was started.`);
      }
    }
    function selectAttempt(id) {
      stopPoll(); epoch++; imageEpoch++; clearEvidence();
      selected = id; snapshot = null; selectedPage = 1; extractionKey = ''; pageKey = '';
      if (uuid(id) && !Array.from($('attempt-select').options).some(option => option.value === id)) {
        $('attempt-select').append(new Option(`New attempt · ${id}`,id));
      }
      $('attempt-select').value = id;
      $('page-progress').replaceChildren(...Array.from({length:pageCount},(_,index) => el('li',`Page ${index+1} · not processed`)));
      $('page-progress').dataset.progress = '';
      $('attempt-details').replaceChildren();
      pair($('attempt-details'),'Attempt ID',id || 'None');
      pair($('attempt-details'),'Inspection',id ? 'Loading the selected attempt' : 'No attempt selected');
      placeholder('Loading the selected attempt…');
      $('proposal-fields').replaceChildren(el('p',id ? 'Loading the selected proposal…' : 'No proposal yet. Processing starts only when you choose it.','empty-state'));
      $('findings').replaceChildren(el('li','No complete proposal findings available.'));
      text($('outcome-label'),id ? 'Loading' : 'No attempt yet');
      text($('attempt-status'),id ? 'Reading the selected attempt…' : 'Received. Choose a profile and start an attempt to create a source preview.');
      const url = new URL(window.location.href);
      if (id) url.searchParams.set('attempt',id); else url.searchParams.delete('attempt');
      window.history.replaceState(null,'',url);
      controls(); loadPage();
      if (uuid(id)) void inspect(epoch);
    }
    async function history() {
      const captured = epoch;
      const record = await api(`/api/documents/${doc}`);
      if (captured !== epoch) return;
      const key = stable(record.attempts.map(a => [a.attempt_id,a.state]));
      if (key !== historyKey) {
        historyKey = key;
        const options = [new Option('No attempt selected','')];
        record.attempts.forEach((attempt,index) => options.push(new Option(`${index+1} · ${attempt.state} · ${attempt.attempt_id}`,attempt.attempt_id)));
        $('attempt-select').replaceChildren(...options); $('attempt-select').value = selected;
      }
    }
    async function start(retry) {
      const profile = $('profile-select').value;
      if (!profiles.has(profile) || !nonce || writing) return;
      const request = {profile_id:profile};
      if (retry) {
        if (!snapshot || !['failed','interrupted'].includes(snapshot.attempt.state)) return;
        request.retry_of_attempt_id = selected;
      }
      writing = true; controls(); error('');
      try {
        const accepted = await api(`/api/documents/${doc}/attempts`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(request)});
        if (!uuid(accepted.attempt_id)) throw new Error('The service did not return an attempt identity. Refresh document history before retrying.');
        selectAttempt(accepted.attempt_id);
        $('attempt-status').focus({preventScroll:true});
        void history().catch(failure => error(failure.message));
      } catch (failure) {
        error(`${failure.message} No automatic retry was started. Refresh history if the outcome is uncertain.`);
        $('action-error').focus();
      }
      finally { writing = false; controls(); }
    }
    $('proposal-fields').addEventListener('click',async event => {
      const button = event.target.closest('button[data-reference]');
      if (!button || !snapshot || !isComplete(snapshot)) return;
      const id = button.dataset.reference;
      if (!sha(id) || !snapshot.evidence_references[id]) return;
      clearEvidence('Resolving the selected source evidence…');
      const token = evidenceEpoch, captured = epoch, attempt = selected;
      referenceAbort = new AbortController();
      try {
        const result = await api(`/api/attempts/${attempt}/evidence/${id}`,{signal:referenceAbort.signal});
        if (token !== evidenceEpoch || captured !== epoch || !button.isConnected) return;
        if (result.reference.attempt_id !== attempt || result.reference.page_number < 1 || result.reference.page_number > pageCount) throw new Error('Evidence does not belong to this attempt/page.');
        currentEvidence = {id,result,label:button.dataset.fieldLabel,button};
        changePage(result.reference.page_number,true);
        button.setAttribute('aria-pressed','true');
        text($('selection-status'),`${currentEvidence.label} · Page ${result.reference.page_number} · Source text: ${result.raw_text === null ? 'unavailable' : result.raw_text}`);
        const details = $('evidence-detail-list');
        pair(details,'Raw evidence text',result.raw_text); pair(details,'Reference identity',id);
        pair(details,'Method',result.reference.method); pair(details,'Observation ID',result.reference.observation_id);
        pair(details,'Canonical box',JSON.stringify(result.canonical_bbox)); pair(details,'Recorded page geometry / transforms',JSON.stringify(result.geometry));
        drawEvidence();
        $('return-to-field').disabled = false;
        $('source-title').focus({preventScroll:true});
        $('source-title').closest('section').scrollIntoView({block:'start'});
      } catch (failure) { if (captured === epoch && token === evidenceEpoch && failure.name !== 'AbortError') text($('selection-status'),`${failure.message} No highlight was drawn.`); }
    });
    $('return-to-field').addEventListener('click',() => {
      if (currentEvidence?.button.isConnected) {
        currentEvidence.button.focus();
        currentEvidence.button.scrollIntoView({block:'center'});
      }
    });
    $('attempt-select').addEventListener('change',() => { error(''); selectAttempt($('attempt-select').value); });
    $('previous-page').addEventListener('click',() => changePage(selectedPage-1));
    $('next-page').addEventListener('click',() => changePage(selectedPage+1));
    $('page-select').addEventListener('change',() => changePage(Number($('page-select').value)));
    $('zoom-select').addEventListener('change',() => {
      const zoom = Number($('zoom-select').value.replace('%',''));
      if (![75,100,125,150,200].includes(zoom)) return;
      $('source-canvas').className = `source-canvas zoom-${zoom}`; drawEvidence();
    });
    $('profile-select').addEventListener('change',controls);
    $('process-button').addEventListener('click',() => start(false));
    $('retry-button').addEventListener('click',() => start(true));
    $('refresh-button').addEventListener('click',() => {
      error(''); stopPoll(); epoch++; void history().catch(failure => error(failure.message));
      if (uuid(selected)) void inspect(epoch);
    });
    window.addEventListener('pagehide',() => { stopPoll(); epoch++; imageEpoch++; clearEvidence(); });
    try {
      const report = await bootstrap();
      const modeLabel = report.llm_enabled ? ' · local LLM extraction' : report.processing_mode === 'audited-native-and-ocr' ? ' · native + reviewed OCR' : ' · native rules';
      $('profile-select').replaceChildren(...report.profiles.map(profile => {
        const option = new Option(`${profile.profile_id}${profiles.has(profile.profile_id) ? modeLabel : ' · unavailable'}`,profile.profile_id);
        option.disabled = !profiles.has(profile.profile_id); return option;
      }));
      $('profile-select').disabled = false;
      controls();
      await history();
      if (uuid(selected)) void inspect(epoch); else { controls(); loadPage(); }
    } catch (failure) { error(`${failure.message} Refresh the page to reconnect.`); }
  }

  if (document.body.dataset.view === 'index') void index();
  else if (document.body.dataset.view === 'document') void workspace();
})();
