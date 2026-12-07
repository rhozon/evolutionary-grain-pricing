/* Interactive part of the evolutionary grain pricing case. Plain JavaScript + Chart.js, from data.json
   (python -m egp.export). The market itself is core.js, the line-for-line port of egp/sim.py. */
(function () {
  'use strict';
  var root = document.getElementById('egp-app');
  if (!root || !window.EGP) return;
  var E = window.EGP, NA = E.NA, NS = E.NS;
  var PT = (document.documentElement.lang || '').toLowerCase().indexOf('pt') === 0;
  var LOC = PT ? 'pt-BR' : 'en-US';
  var COL = { model: '#0f766e', obs: '#475569', routine: '#b45309', learner: '#6d28d9', you: '#0369a1', nash: '#15803d', mono: '#be123c' };
  var T = PT ? {
    phiX: 'Frete por km (x calibrado)', dhX: 'Pressão da safra sobre quem guarda (x calibrado)', rhoS: 'Chance semanal de rever a rotina quando insatisfeito',
    parNote: 'Mudar frete ou pressão da safra refaz o mercado. Quem aprende mantém as tabelas Q treinadas com os valores calibrados, sobre a nova grade de margens.',
    mapT: 'Praças do Paraná: preço do modelo como fração da CBOT (cor) e tamanho do maior comprador (raio)', lon: 'Longitude', lat: 'Latitude',
    upd: 'Atualização da semana que passou', updH: ['Estado', 'Ação (margem)', 'Explorou?', 'Recompensa (ganho)', 'Q antes', 'Q depois'],
    updNote: 'Q novo = Q antigo + 0,15 x (recompensa + 0,95 x melhor Q do estado seguinte - Q antigo).', expl: 'Continuar explorando (ε decai como no treino)',
    dPre: 'Margem dos rivais, semanas 1 a 8: com desvio menos sem', noDev: 'O lance mais lucrativo da semana é o que esse comprador já ia dar: não há desvio a responder. Escolha outra margem no seletor ou outra praça.',
    loading: 'Carregando...', failed: 'Não foi possível carregar os dados. Recarregue a página para tentar de novo.',
    product: 'Grão', soy: 'Soja', corn: 'Milho', learners: 'Compradores que aprendem (Q-learning) por praça',
    lnone: 'Nenhum: só rotinas', lone: 'Um, entre rotinas', lall: 'Todos', seed: 'Semente',
    tabs: ['Mercado semana a semana', 'Dentro da cabeça do comprador', 'Seleção, 2001-2025', 'Teste de punição', 'Você é um comprador', 'Modelo x dados'],
    start: 'Começar em', next: 'Próxima semana', play: 'Rodar', pause: 'Pausar', reset: 'Recomeçar', speed: 'Semanas por passo',
    week: 'Semana', cbot: 'CBOT em R$/saca', harvest: 'Safra', yes: 'sim', no: 'não', basisM: 'Basis médio do modelo', basisO: 'Basis médio observado',
    ofCbot: 'do preço CBOT', searches: 'Rotinas revistas na semana', delta: 'Índice de conluio (Δ) desde o início',
    pathT: 'Basis relativo médio das 19 praças: modelo e observado (preço / CBOT - 1)', modelL: 'Modelo', obsL: 'Observado (SIMA)',
    tblH: ['Praça', 'km até Paranaguá', 'Netback R$/saca', 'Preço do modelo', 'Preço observado', 'Compradores (tipo, tamanho, margem % CBOT)'],
    chipNote: 'R = rotina (Nelson-Winter), Q = aprende por reforço, V = você. Clique numa praça para ver por dentro.',
    say0: 'Cada semana: o preço da CBOT chega, cada comprador fixa seu lance, os produtores dividem o grão pelo melhor preço ou guardam, e cada um aprende com o que ganhou.',
    market: 'Praça', buyer: 'Comprador', routineT: 'Rotina', learnerT: 'Aprende por reforço', youT: 'Você',
    target: 'Margem alvo m* (fora da safra)', kappa: 'Desconto de safra κ', beta: 'Repasse da CBOT β', lam: 'Ajuste ao alvo λ',
    asp: 'Aspiração (ganho que considera bom)', earn: 'Ganho da última semana', lastEv: 'O que fez na última semana',
    ev: ['manteve a rotina (ganho acima da aspiração, ou não procurou)', 'imitou o rival mais lucrativo', 'experimentou uma variação da rotina (mutação)'],
    rule: 'Regra: repassa β da variação do netback e fecha λ da distância até o alvo (m* + κ na safra). Só revê a rotina quando o ganho fica abaixo da aspiração (satisficing, Simon), e então imita o melhor rival ou muta.',
    state: 'Estado que ele vê', stH: 'safra agora', stOwn: 'sua margem na semana passada', stRiv: 'margem média dos rivais na semana passada',
    qT: 'Valor aprendido de cada margem possível neste estado (Q)', qAx: 'Q (ganho descontado, em fração da CBOT)', margAx: 'Margem (% do preço CBOT)',
    qNote: 'Ele escolhe a margem de maior Q. Q junta o ganho de hoje e o valor do estado que a escolha cria para amanhã: é aí que nasce a ameaça de punição.',
    histT: 'Margem deste comprador nas últimas semanas', aspL: 'Aspiração', earnL: 'Ganho', margL: 'Margem',
    noHist: 'Avance algumas semanas na primeira aba para ver o histórico.', dead: 'Esta vaga está vazia: o comprador saiu e a vaga espera um entrante.',
    runSel: 'Rodar 2001-2025', selSay: 'Roda a trajetória real da CBOT inteira com seleção: quem ganha menos que a média encolhe, quem cai abaixo de 20% do tamanho sai, e a vaga vai para um entrante que copia o mais lucrativo.',
    sizeT: 'Fatia do tamanho dos compradores que aprendem', kapT: 'Rotinas: margem alvo m* e desconto de safra κ (média das praças)',
    kapNote: 'A linha tracejada é quanto a margem de Nash sobe na safra, quando guardar o grão vale menos para o produtor. Se κ chega perto dela, a seleção descobriu sozinha o desconto de safra.',
    exits: 'Saídas', entries: 'Entradas', deltaY: 'Índice de conluio Δ, 2001-2025', learnSize: 'Tamanho dos que aprendem no fim', mstarL: 'm* médio', kapL: 'κ médio', gapL: 'Diferença de Nash safra - entressafra',
    punSay: 'O mercado depois do treino, com o calendário da safra se repetindo e o preço CBOT parado. Na primeira semana fora da safra depois de três anos, o comprador 1 da praça escolhida aumenta o lance (margem menor) por uma semana, o desvio que mais paga naquela semana. O mesmo mercado também roda sem o desvio (linhas tracejadas): a diferença entre os dois é a resposta ao desvio.',
    punCfg: 'Quem compra', punAll: 'Todos aprendem', punOne: 'Um aprende, rivais são rotinas', punAct: 'Desvio (margem por uma semana)', bestDev: 'o mais lucrativo na semana',
    punRun: 'Desviar', punT: 'Margens depois do desvio (% do preço CBOT)', devL: 'Quem desviou', rivL: 'Rivais (média)', devB: 'Quem desviou, sem desvio', rivB: 'Rivais, sem desvio', nashL: 'Nash', monoL: 'Monopsônio conjunto',
    punNote: 'Se os rivais baixam a margem (pagam mais) nas semanas seguintes em relação ao caminho sem desvio, há punição, o mecanismo que sustenta margens acima de Nash em Calvano et al. (2020). Se as linhas cheias e tracejadas dos rivais coincidem, não há. Rotinas não punem: só mudam quando o próprio ganho cai.',
    needL: 'Escolha um cenário com pelo menos um comprador que aprende.',
    youSay: 'Você assume a vaga de um comprador numa praça. A cada semana escolha quanto abaixo do netback vai pagar ao produtor. Pague pouco e ganha muito por saca, mas compra pouco; pague demais e compra tudo sem margem. Se o seu ganho ficar muito abaixo dos rivais, você encolhe e sai do mercado.',
    yourM: 'Sua margem (R$/saca abaixo do netback)', yourBid: 'Seu lance', rivBid: 'Melhor lance rival', yourShare: 'Sua fatia do grão', yourK: 'Seu tamanho',
    yourEarn: 'Seu ganho acumulado', rivEarn: 'Ganho acumulado médio dos rivais', perBags: 'R$ por 100 sacas ofertadas na semana, somado',
    youStart: 'Começar o jogo', matchBest: 'Igualar o melhor rival', out: 'Você saiu do mercado: seu ganho ficou tão abaixo dos rivais que seu tamanho caiu abaixo do mínimo. Recomece para tentar de novo.',
    youT2: 'Lances na sua praça (R$/saca)', youL: 'Você', bestRivL: 'Melhor rival', netbL: 'Netback',
    momT: 'Momentos: dados contra o modelo calibrado', momH: ['Momento', 'Dados 2001-2018', 'Modelo', 't', 'Dados 2019-2025', 'Modelo', 't'],
    momNames: { mean_rb: 'Basis relativo médio', km_slope: 'Inclinação por 100 km', disp: 'Dispersão das praças', ar1_local: 'AR(1) do basis local', sd_dlocal: 'Desvio da variação semanal local', harvest: 'Efeito safra', beta1: 'Repasse em 1 semana (conferência)', beta4: 'Repasse em 4 semanas (conferência)', asym: 'Assimetria do repasse (conferência)' },
    momNote: 't = (modelo - dados) / desvio de bootstrap em blocos de 52 semanas. Os três últimos não entram na calibração: o preço observado carrega o prêmio de Paranaguá, que o modelo não vê.',
    fitT: 'Ajuste por número de compradores por praça (N)', fitH: ['N', 'J', 'c0', 'φ', 'μ', 'dh', 'ρz', 'σz'],
    e1T: 'Mais compradores que aprendem: conluio e preço ao produtor (média de 3 sementes, 2001-2025)', e1H: ['Compradores que aprendem', 'Δ', 'Δ na safra', 'Δ fora da safra', 'Lucro / lucro de Nash', 'Basis relativo', 'Tamanho dos que aprendem no fim', 'Convergiram no treino'],
    e4T: 'Episódios reais: basis relativo médio', episode: 'Episódio', routinesL: 'Modelo, só rotinas', learnersL: 'Modelo, todos aprendem',
    e5T: 'Armazenagem e frete: basis relativo médio (fração do preço CBOT)', e5H: ['Compradores', 'Cenário', 'Basis médio', 'Diferença safra - entressafra', 'Praças distantes'],
    e5c: { base: 'Calibrado', storage: 'Mais armazenagem na fazenda (dh pela metade)', freight: 'Frete 30% mais barato (φ x 0,7)' }, e5k: { routines: 'Só rotinas', learners: 'Todos aprendem' },
    eps: { '2012': 'Seca nos EUA, 2012', '2020-22': 'Alta de 2020-2022', '2023-24': 'Queda de 2023-2024' },
    e1Note: 'Δ vem dos lucros médios dos 25 anos (Calvano et al.): 0 no lucro de Nash, 1 no de monopsônio conjunto. Fora da safra os dois lucros ficam muito próximos, então pequenas diferenças de lucro movem muito o Δ; a coluna lucro / lucro de Nash é a leitura mais estável.',
    calv: 'Conferência do algoritmo no ambiente de Calvano et al. (2020): Δ médio {m} em {k} sementes (de {a} a {b}).',
    corr: 'Correlação semanal do basis médio com o observado: só rotinas {r}, todos aprendem {l}.'
  } : {
    phiX: 'Freight per km (x calibrated)', dhX: 'Harvest pressure on storing farmers (x calibrated)', rhoS: 'Weekly chance of revising the routine when unsatisfied',
    parNote: 'Changing freight or harvest pressure rebuilds the market. Learners keep the Q tables trained at the calibrated values, applied to the new grid of margins.',
    mapT: 'Markets in Paraná: model price as a share of CBOT (colour) and size of the largest buyer (radius)', lon: 'Longitude', lat: 'Latitude',
    upd: 'Update from the week that just passed', updH: ['State', 'Action (margin)', 'Explored?', 'Reward (earnings)', 'Q before', 'Q after'],
    updNote: 'New Q = old Q + 0.15 x (reward + 0.95 x best Q of the next state - old Q).', expl: 'Keep exploring (ε decays as in training)',
    dPre: "Rivals' margin, weeks 1 to 8: with minus without the deviation", noDev: 'The most profitable bid this week is the one this buyer would make anyway: there is no deviation to answer. Pick another margin in the selector, or another market.',
    loading: 'Loading...', failed: 'The data could not be loaded. Reload the page to try again.',
    product: 'Grain', soy: 'Soybeans', corn: 'Corn', learners: 'Buyers who learn (Q-learning) per market',
    lnone: 'None: routines only', lone: 'One, among routines', lall: 'All', seed: 'Seed',
    tabs: ['The market, week by week', "Inside a buyer's head", 'Selection, 2001-2025', 'Punishment test', 'You are a buyer', 'Model against data'],
    start: 'Start in', next: 'Next week', play: 'Run', pause: 'Pause', reset: 'Restart', speed: 'Weeks per step',
    week: 'Week', cbot: 'CBOT in R$/bag', harvest: 'Harvest', yes: 'yes', no: 'no', basisM: 'Model mean basis', basisO: 'Observed mean basis',
    ofCbot: 'of the CBOT price', searches: 'Routines revised this week', delta: 'Collusion index (Δ) since the start',
    pathT: 'Mean relative basis of the 19 markets: model and observed (price / CBOT - 1)', modelL: 'Model', obsL: 'Observed (SIMA)',
    tblH: ['Market', 'km to Paranaguá', 'Netback R$/bag', 'Model price', 'Observed price', 'Buyers (type, size, margin % CBOT)'],
    chipNote: 'R = routine (Nelson-Winter), Q = learns by reinforcement, Y = you. Click a market to look inside.',
    say0: 'Each week: the CBOT price arrives, each buyer sets its bid, farmers split their grain by the best price or store it, and each buyer learns from what it earned.',
    market: 'Market', buyer: 'Buyer', routineT: 'Routine', learnerT: 'Learns by reinforcement', youT: 'You',
    target: 'Target margin m* (off-season)', kappa: 'Harvest discount κ', beta: 'CBOT pass-through β', lam: 'Adjustment to target λ',
    asp: 'Aspiration (what it counts as a good week)', earn: "Last week's earnings", lastEv: 'What it did last week',
    ev: ['kept its routine (earnings above aspiration, or did not search)', 'imitated the most profitable rival', 'tried a variation of its routine (mutation)'],
    rule: 'Rule: passes through β of the change in the netback and closes λ of the gap to its target (m* + κ at harvest). It revises the routine only when earnings fall below its aspiration (satisficing, Simon), and then imitates the best rival or mutates.',
    state: 'The state it sees', stH: 'harvest now', stOwn: 'its margin last week', stRiv: "rivals' mean margin last week",
    qT: 'Learned value of each possible margin in this state (Q)', qAx: 'Q (discounted earnings, as a share of CBOT)', margAx: 'Margin (% of the CBOT price)',
    qNote: 'It picks the margin with the highest Q. Q adds today\'s earnings to the value of the state the choice creates for tomorrow: that is where the threat of punishment comes from.',
    histT: "This buyer's margin in recent weeks", aspL: 'Aspiration', earnL: 'Earnings', margL: 'Margin',
    noHist: 'Advance a few weeks in the first tab to see the history.', dead: 'This slot is empty: the buyer left and the slot waits for an entrant.',
    runSel: 'Run 2001-2025', selSay: 'Runs the whole real CBOT path with selection: buyers who earn less than the average shrink, a buyer below 20% of its size leaves, and the slot goes to an entrant who copies the most profitable one.',
    sizeT: 'Share of size held by buyers who learn', kapT: 'Routines: target margin m* and harvest discount κ (mean over markets)',
    kapNote: 'The dashed line is how much the Nash margin rises at harvest, when storing grain is worth less to the farmer. If κ approaches it, selection has found the harvest discount on its own.',
    exits: 'Exits', entries: 'Entries', deltaY: 'Collusion index Δ, 2001-2025', learnSize: 'Size of learners at the end', mstarL: 'Mean m*', kapL: 'Mean κ', gapL: 'Nash gap, harvest - off-season',
    punSay: 'The market after training, with the harvest calendar repeating and the CBOT price held still. In the first off-season week after three years, buyer 1 in the chosen market raises its bid (a lower margin) for one week, the deviation that pays most that week. The same market also runs without the deviation (dashed lines): the gap between the two is the answer to the deviation.',
    punCfg: 'Who buys', punAll: 'All learn', punOne: 'One learns, rivals are routines', punAct: 'Deviation (margin for one week)', bestDev: 'the most profitable that week',
    punRun: 'Deviate', punT: 'Margins after the deviation (% of the CBOT price)', devL: 'The deviator', rivL: 'Rivals (mean)', devB: 'The deviator, no deviation', rivB: 'Rivals, no deviation', nashL: 'Nash', monoL: 'Joint monopsony',
    punNote: 'If the rivals cut their margin (pay more) in the following weeks compared with the path without the deviation, there is punishment, the mechanism that sustains margins above Nash in Calvano et al. (2020). If the rivals\' solid and dashed lines coincide, there is none. Routines do not punish: they change only when their own earnings fall.',
    needL: 'Pick a scenario with at least one buyer who learns.',
    youSay: 'You take a buyer\'s slot in one market. Each week choose how far below the netback you pay the farmer. Pay little and you earn a lot per bag but buy little; pay too much and you buy everything at no margin. If your earnings fall far below your rivals\', you shrink and leave the market.',
    yourM: 'Your margin (R$/bag below the netback)', yourBid: 'Your bid', rivBid: 'Best rival bid', yourShare: 'Your share of the grain', yourK: 'Your size',
    yourEarn: 'Your cumulative earnings', rivEarn: "Rivals' mean cumulative earnings", perBags: 'R$ per 100 bags offered each week, summed',
    youStart: 'Start the game', matchBest: 'Match the best rival', out: 'You are out of the market: your earnings fell so far below your rivals\' that your size dropped below the minimum. Restart to try again.',
    youT2: 'Bids in your market (R$/bag)', youL: 'You', bestRivL: 'Best rival', netbL: 'Netback',
    momT: 'Moments: data against the calibrated model', momH: ['Moment', 'Data 2001-2018', 'Model', 't', 'Data 2019-2025', 'Model', 't'],
    momNames: { mean_rb: 'Mean relative basis', km_slope: 'Slope per 100 km', disp: 'Dispersion across markets', ar1_local: 'AR(1) of local basis', sd_dlocal: 'Sd of weekly local change', harvest: 'Harvest effect', beta1: 'Pass-through, 1 week (check)', beta4: 'Pass-through, 4 weeks (check)', asym: 'Pass-through asymmetry (check)' },
    momNote: 't = (model - data) / bootstrap sd with 52-week blocks. The last three are not calibration targets: the observed price carries the Paranaguá premium, which the model does not see.',
    fitT: 'Fit by number of buyers per market (N)', fitH: ['N', 'J', 'c0', 'φ', 'μ', 'dh', 'ρz', 'σz'],
    e1T: 'More buyers who learn: collusion and the farm-gate price (mean of 3 seeds, 2001-2025)', e1H: ['Buyers who learn', 'Δ', 'Δ at harvest', 'Δ off-season', 'Profit / Nash profit', 'Relative basis', 'Size of learners at the end', 'Converged in training'],
    e4T: 'Real episodes: mean relative basis', episode: 'Episode', routinesL: 'Model, routines only', learnersL: 'Model, all learn',
    e5T: 'Storage and freight: mean relative basis (share of the CBOT price)', e5H: ['Buyers', 'Scenario', 'Mean basis', 'Harvest - off-season', 'Distant markets'],
    e5c: { base: 'Calibrated', storage: 'More on-farm storage (dh halved)', freight: 'Freight 30% cheaper (φ x 0.7)' }, e5k: { routines: 'Routines only', learners: 'All learn' },
    eps: { '2012': 'US drought, 2012', '2020-22': 'The 2020-2022 boom', '2023-24': 'The 2023-2024 fall' },
    e1Note: 'Δ comes from profits averaged over the 25 years (Calvano et al.): 0 at the Nash profit, 1 at the joint-monopsony profit. Off-season the two profits are very close, so small profit gaps move Δ a lot; the profit / Nash profit column is the steadier reading.',
    calv: 'Check of the algorithm in the environment of Calvano et al. (2020): mean Δ {m} over {k} seeds ({a} to {b}).',
    corr: 'Weekly correlation of the mean basis with the observed one: routines only {r}, all learn {l}.'
  };

  // ------------------------------------------------------------ helpers
  function el(tag, attrs, kids) {
    var x = document.createElement(tag);
    if (attrs) for (var k in attrs) {
      if (k === 'text') x.textContent = attrs[k];
      else if (k === 'html') x.innerHTML = attrs[k];
      else if (k.slice(0, 2) === 'on') x.addEventListener(k.slice(2), attrs[k]);
      else x.setAttribute(k, attrs[k]);
    }
    (kids || []).forEach(function (c) { if (c != null) x.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return x;
  }
  function num(v, d) { return v == null || !isFinite(v) ? 'n/a' : v.toLocaleString(LOC, { minimumFractionDigits: d, maximumFractionDigits: d }); }
  function pct(v, d) { return v == null || !isFinite(v) ? 'n/a' : num(100 * v, d === undefined ? 1 : d) + '%'; }
  function brl(v) { return v == null || !isFinite(v) ? 'n/a' : 'R$ ' + num(v, 2); }
  function fill(s, o) { return s.replace(/\{(\w+)\}/g, function (_, k) { return o[k]; }); }
  function ctl(label, input, out) { return el('label', { 'class': 'egp-ctl' }, [el('span', { text: label }), input, out || null]); }
  function select(opts, val, on) {
    var s = el('select', { onchange: function () { on(s.value); } });
    opts.forEach(function (o) { var op = el('option', { value: o[0], text: o[1] }); if (String(o[0]) === String(val)) op.selected = true; s.appendChild(op); });
    return s;
  }
  function card(l, v, s) { return el('div', { 'class': 'egp-card' }, [el('div', { 'class': 'egp-card-l', text: l }), el('div', { 'class': 'egp-card-v', text: v }), s ? el('div', { 'class': 'egp-card-s', text: s }) : null]); }
  function table(head, rows) {
    var t = el('table', { 'class': 'egp-table' }), th = el('tr');
    head.forEach(function (h) { th.appendChild(el('th', { text: h })); });
    t.appendChild(el('thead', null, [th]));
    var tb = el('tbody');
    rows.forEach(function (r) { var tr = el('tr'); r.forEach(function (c) { tr.appendChild(c instanceof Node ? el('td', null, [c]) : el('td', { text: c })); }); tb.appendChild(tr); });
    t.appendChild(tb);
    return t;
  }
  var charts = {};
  function chart(id, holder, cfg) {
    if (charts[id]) charts[id].destroy();
    var box = el('div', { 'class': 'egp-chart' + (cfg.short ? ' short' : '') }), cv = el('canvas');
    box.appendChild(cv); holder.appendChild(box);
    cfg.options = cfg.options || {};
    cfg.options.responsive = true; cfg.options.maintainAspectRatio = false; cfg.options.animation = false;
    charts[id] = new Chart(cv, cfg);
    return charts[id];
  }
  function line(label, data, color, extra) {
    var d = { label: label, data: data, borderColor: color, backgroundColor: color, borderWidth: 2, pointRadius: 0, tension: 0, spanGaps: false };
    for (var k in extra || {}) d[k] = extra[k];
    return d;
  }
  function axes(xT, yT, yFmt) {
    return { x: { title: { display: !!xT, text: xT }, ticks: { maxTicksLimit: 8, autoSkip: true } },
      y: { title: { display: !!yT, text: yT }, ticks: { callback: yFmt || function (v) { return v; } } } };
  }
  function b64f32(s) {
    var bin = atob(s), u = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
    return new Float32Array(u.buffer);
  }

  // ------------------------------------------------------------ state and market
  var D, S = { product: 'soy', learners: 'none', seed: 1, tab: 0, phiX: 1, dhX: 1, rho: null, explore: false }, P, RT = null, timer = null;

  function kOf(P, l) { return l === 'none' ? 0 : l === 'one' ? 1 : P.n; }
  function makeMarket(k, seed, human) {
    var R = P.regions.length, n = P.n, Q = null;
    if (k > 0) {
      Q = new Float64Array(R * n * NS * NA);
      var tabs = k === 1 ? P.Qt.k1 : P.Qt.kn, sz = NS * NA;
      for (var r = 0; r < R; r++) for (var i = 0; i < k; i++) Q.set(tabs.subarray(i * sz, (i + 1) * sz), (r * n + i) * sz);
    }
    var th = P.theta, par = P.par.slice(), cal = S.phiX === 1 && S.dhX === 1;
    par[1] = th.dh * S.dhX;
    if (S.rho != null) par[2] = S.rho;
    var nrel = P.regions.map(function (x) { return cal ? x.nrel : 1 - th.c0 - th.phi * S.phiX * x.km / 100; });
    var grid = cal ? P.grid : E.marginGrid(par[0], par[1], n, D.D0);
    return new E.Market({ nrel: nrel, n: n, par: par, learnerShare: k / n, seed: seed, grid: grid, Q: Q });
  }
  function hAt(t) { return +P.harv[t]; }
  function warm(mk) {
    var B = 520;
    for (var t = 0; t < B; t++) mk.step(P.F[0], +P.harv[t % 52], t + 1 < B ? +P.harv[(t + 1) % 52] : hAt(0));
  }
  function stepReal(mk, t, opts) {
    opts = opts || {};
    if (S.explore) { opts.explore = true; opts.step0 = 750000; }
    return mk.step(P.F[t], hAt(t), t + 1 < P.F.length ? hAt(t + 1) : hAt(t), opts);
  }
  /* Calvano's index on mean profits over the weeks run so far (experiments.aggregate_delta): each week,
     the mean over markets of profit per buyer and of the Nash and joint-monopsony profits. */
  function acc0() { return { pi: 0, pn: 0, pm: 0, c: 0 }; }
  function accAdd(a, w, h) {
    var n = P.n, R = P.regions.length, mu = P.par[0], A = (D.D0 + P.par[1] * h) / mu, x = [0, 0, 0], c = 0;
    for (var r = 0; r < R; r++) {
      var p = E.profitParts(Array.from(w.s.slice(r * n, r * n + n)), Array.from(w.m.slice(r * n, r * n + n)), Array.from(w.K.slice(r * n, r * n + n)), A, mu);
      if (p) { x[0] += p[0]; x[1] += p[1]; x[2] += p[2]; c++; }
    }
    if (c) { a.pi += x[0] / c; a.pn += x[1] / c; a.pm += x[2] / c; a.c++; }
  }
  function accDelta(a) { return a.c ? (a.pi - a.pn) / (a.pm - a.pn) : NaN; }
  function meanRb(w, t) { var s = 0, c = 0; for (var r = 0; r < w.price.length; r++) if (isFinite(w.price[r])) { s += w.price[r] / P.F[t] - 1; c++; } return c ? s / c : NaN; }
  function obsRb(r, t) { var v = P.obs[r][t]; return v == null ? null : v / 1000; }
  function obsMean(t) { return P.obsMean[t] == null ? null : P.obsMean[t] / 1000; }

  function newRun(startIdx) {
    stop();
    var mk = makeMarket(kOf(P, S.learners), S.seed);
    warm(mk);
    var t = 0, w = null;
    for (; t < startIdx; t++) w = stepReal(mk, t);
    RT = { mk: mk, t: t, w: w, start: startIdx, acc: acc0(), lab: [], model: [], obs: [], hist: [], sel: { r: 0, i: 0 } };
  }
  function advance(k) {
    for (var j = 0; j < k && RT.t < P.F.length; j++) {
      var t = RT.t, w = stepReal(RT.mk, t), asp = Float64Array.from(RT.mk.asp);
      RT.w = w; RT.t++; accAdd(RT.acc, w, hAt(t));
      RT.lab.push(P.weeks[t]); RT.model.push(meanRb(w, t)); RT.obs.push(obsMean(t));
      RT.hist.push({ t: t, m: w.m, e: w.e, asp: asp, ev: w.ev, K: w.K, typ: w.typ });
      if (RT.hist.length > 156) RT.hist.shift();
    }
  }
  function stop() { if (timer) { clearInterval(timer); timer = null; } }

  // ------------------------------------------------------------ layout
  var body, tabsBox, top;
  function build() {
    root.innerHTML = '';
    top = el('div', { 'class': 'egp-top' });
    top.appendChild(ctl(T.product, select([['soy', T.soy], ['corn', T.corn]], S.product, function (v) { S.product = v; setProduct(); render(); })));
    top.appendChild(ctl(T.learners, select([['none', T.lnone], ['one', T.lone], ['all', T.lall]], S.learners, function (v) { S.learners = v; RT = null; render(); })));
    top.appendChild(ctl(T.seed, select([[1, '1'], [2, '2'], [3, '3'], [4, '4'], [5, '5']], S.seed, function (v) { S.seed = +v; RT = null; render(); })));
    root.appendChild(top);
    var pars = el('div', { 'class': 'egp-top' });
    function rng(label, min, max, stp, val, fmt, on) {
      var inp = el('input', { type: 'range', min: min, max: max, step: stp, value: val }), o = el('output', { text: fmt(+val) });
      inp.addEventListener('input', function () { o.textContent = fmt(+inp.value); });
      inp.addEventListener('change', function () { on(+inp.value); RT = null; render(); });
      return ctl(label, inp, o);
    }
    pars.appendChild(rng(T.phiX, 0.5, 1.5, 0.05, S.phiX, function (v) { return num(v, 2); }, function (v) { S.phiX = v; }));
    pars.appendChild(rng(T.dhX, 0, 2, 0.1, S.dhX, function (v) { return num(v, 1); }, function (v) { S.dhX = v; }));
    pars.appendChild(rng(T.rhoS, 0.05, 0.6, 0.05, S.rho == null ? 0.25 : S.rho, function (v) { return pct(v, 0); }, function (v) { S.rho = v; }));
    var ex = el('input', { type: 'checkbox' }); ex.checked = S.explore;
    ex.addEventListener('change', function () { S.explore = ex.checked; });
    pars.appendChild(el('label', { 'class': 'egp-ctl' }, [el('span', { text: T.expl }), ex]));
    root.appendChild(pars);
    root.appendChild(el('p', { 'class': 'egp-note', text: T.parNote }));
    tabsBox = el('div', { 'class': 'egp-tabs' });
    T.tabs.forEach(function (name, i) {
      tabsBox.appendChild(el('button', { type: 'button', text: name, onclick: function () { S.tab = i; render(); } }));
    });
    root.appendChild(tabsBox);
    body = el('div');
    root.appendChild(body);
  }
  function setProduct() {
    P = D.products[S.product];
    if (!P.Qt) P.Qt = { k1: b64f32(P.Q.k1), kn: b64f32(P.Q.kn) };
    RT = null;
  }
  function render() {
    stop();
    Array.prototype.forEach.call(tabsBox.children, function (b, i) { b.className = i === S.tab ? 'on' : ''; });
    for (var id in charts) { charts[id].destroy(); delete charts[id]; }
    body.innerHTML = '';
    [tabMarket, tabHead, tabSelection, tabPunish, tabYou, tabData][S.tab]();
  }

  // ------------------------------------------------------------ tab 1: the market, week by week
  function yearIndex(y) { for (var t = 0; t < P.weeks.length; t++) if (+P.weeks[t].slice(0, 4) >= y) return t; return 0; }
  function tabMarket() {
    if (!RT) newRun(yearIndex(2019));
    body.appendChild(el('p', { 'class': 'egp-say', text: T.say0 }));
    var years = []; for (var y = 2002; y <= 2025; y++) years.push([y, String(y)]);
    var cur = +P.weeks[RT.start].slice(0, 4), speed = 1;
    var ctls = el('div', { 'class': 'egp-ctls' });
    ctls.appendChild(ctl(T.start, select(years, cur, function (v) { newRun(yearIndex(+v)); render(); })));
    var sp = select([[1, '1'], [4, '4'], [13, '13'], [52, '52']], 1, function (v) { speed = +v; });
    ctls.appendChild(ctl(T.speed, sp));
    body.appendChild(ctls);
    var playB = el('button', { type: 'button', 'class': 'main', text: T.play });
    var btns = el('div', { 'class': 'egp-btns' }, [
      el('button', { type: 'button', text: T.next, onclick: function () { advance(speed); draw(); } }),
      playB,
      el('button', { type: 'button', text: T.reset, onclick: function () { newRun(RT.start); render(); } })]);
    playB.onclick = function () {
      if (timer) { stop(); playB.textContent = T.play; return; }
      playB.textContent = T.pause;
      timer = setInterval(function () { if (RT.t >= P.F.length) { stop(); playB.textContent = T.play; return; } advance(speed); draw(); }, 350);
    };
    body.appendChild(btns);
    var cards = el('div', { 'class': 'egp-cards' }), plot = el('div'), tbl = el('div'), sp = el('div', { 'class': 'egp-split' }), mapBox = el('div');
    body.appendChild(cards); sp.appendChild(plot); sp.appendChild(mapBox); body.appendChild(sp); body.appendChild(tbl);
    var mp = chart('map', mapBox, { type: 'scatter', data: { datasets: [{ label: '', data: [], pointRadius: [], backgroundColor: [] }] },
      options: { plugins: { legend: { display: false }, title: { display: true, text: T.mapT },
        tooltip: { callbacks: { label: function (c) { return c.raw.name + ': ' + pct(c.raw.v); } } } },
        scales: { x: { title: { display: true, text: T.lon } }, y: { title: { display: true, text: T.lat } } } } });
    body.appendChild(el('p', { 'class': 'egp-note', text: T.chipNote }));
    var ch = chart('path', plot, { type: 'line', data: { labels: [], datasets: [line(T.modelL, [], COL.model), line(T.obsL, [], COL.obs, { borderDash: [5, 3] })] },
      options: { plugins: { title: { display: true, text: T.pathT } }, scales: axes('', '', function (v) { return pct(v, 0); }) } });
    function draw() {
      var t = RT.t - 1, w = RT.w;
      cards.innerHTML = '';
      if (!w || t < 0) return;
      var srch = 0; for (var r = 0; r < w.search.length; r++) srch += w.search[r];
      cards.appendChild(card(T.week, P.weeks[t]));
      cards.appendChild(card(T.cbot, brl(P.F[t])));
      cards.appendChild(card(T.harvest, hAt(t) ? T.yes : T.no));
      cards.appendChild(card(T.basisM, pct(meanRb(w, t)), T.ofCbot));
      cards.appendChild(card(T.basisO, pct(obsMean(t)), T.ofCbot));
      cards.appendChild(card(T.searches, String(srch)));
      cards.appendChild(card(T.delta, num(accDelta(RT.acc), 2)));
      ch.data.labels = RT.lab; ch.data.datasets[0].data = RT.model; ch.data.datasets[1].data = RT.obs; ch.update();
      var vals = P.regions.map(function (reg, r) { return w.price[r] / P.F[t] - 1; }), lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals);
      mp.data.datasets[0].data = P.regions.map(function (reg, r) { return { x: reg.lon, y: reg.lat, name: reg.name, v: vals[r] }; });
      mp.data.datasets[0].pointRadius = P.regions.map(function (reg, r) { var k = 0; for (var i = 0; i < P.n; i++) k = Math.max(k, w.K[r * P.n + i]); return 4 + 4 * k; });
      mp.data.datasets[0].backgroundColor = vals.map(function (v) { var z = hi > lo ? (v - lo) / (hi - lo) : 0.5; return 'rgba(15,118,110,' + (0.25 + 0.75 * z).toFixed(2) + ')'; });
      mp.update();
      tbl.innerHTML = '';
      var rows = P.regions.map(function (reg, r) {
        var chips = el('span'), n = P.n;
        for (var i = 0; i < n; i++) {
          var b = r * n + i, ty = w.typ[b];
          chips.appendChild(el('span', { 'class': 'egp-chip ' + (ty < 0 ? 'x' : ty === 1 ? 'q' : 'r'),
            text: ty < 0 ? '-' : (ty === 1 ? 'Q' : 'R') + ' ' + num(w.K[b], 2) + ' ' + pct(w.m[b]) }));
        }
        var o = obsRb(r, t);
        return [reg.name, num(reg.km, 0), brl(w.N[r]), brl(w.price[r]), o == null ? 'n/a' : brl((1 + o) * P.F[t]), chips];
      });
      var tb = table(T.tblH, rows);
      Array.prototype.forEach.call(tb.tBodies[0].rows, function (tr, r) {
        tr.style.cursor = 'pointer';
        if (RT.sel.r === r) tr.className = 'sel';
        tr.addEventListener('click', function () { RT.sel.r = r; S.tab = 1; render(); });
      });
      tbl.appendChild(tb);
    }
    if (!RT.w) advance(1);
    draw();
  }

  // ------------------------------------------------------------ tab 2: inside a buyer's head
  function tabHead() {
    if (!RT) { newRun(yearIndex(2019)); advance(1); }
    var n = P.n, ctls = el('div', { 'class': 'egp-ctls' });
    ctls.appendChild(ctl(T.market, select(P.regions.map(function (x, r) { return [r, x.name]; }), RT.sel.r, function (v) { RT.sel.r = +v; render(); })));
    var bs = []; for (var i = 0; i < n; i++) bs.push([i, T.buyer + ' ' + (i + 1)]);
    ctls.appendChild(ctl(T.buyer, select(bs, RT.sel.i, function (v) { RT.sel.i = +v; render(); })));
    body.appendChild(ctls);
    var mk = RT.mk, r = RT.sel.r, i = RT.sel.i, b = r * n + i, t = RT.t - 1, F = P.F[Math.max(t, 0)];
    function stateNow() {
      var hh = hAt(Math.min(RT.t, P.F.length - 1)), rv = 0, c = 0;
      for (var j = 0; j < n; j++) if (j !== i && mk.K[r * n + j] > 0) { rv += mk.mlast[r * n + j]; c++; }
      var avg = c ? rv / c : P.grid[NA >> 1], ri = 0, bd = Infinity;
      mk.grid.forEach(function (g, k) { if (Math.abs(g - avg) < bd) { bd = Math.abs(g - avg); ri = k; } });
      return { h: hh, own: mk.kprev[b], riv: ri, idx: hh * NA * NA + mk.kprev[b] * NA + ri };
    }
    body.appendChild(el('div', { 'class': 'egp-btns' }, [el('button', { type: 'button', 'class': 'main', text: T.next, onclick: function () {
      if (mk.typ[b] === 1 && mk.K[b] > 0) {
        var st = stateNow(), q0 = Array.from(mk.Q.slice((b * NS + st.idx) * NA, (b * NS + st.idx + 1) * NA));
        advance(1);
        var w = RT.w, a = w.act[b], greedy = 0;
        for (var k = 1; k < NA; k++) if (q0[k] > q0[greedy]) greedy = k;
        RT.upd = { b: b, st: st, a: a, explored: a !== greedy, e: w.e[b], before: q0[a], after: mk.Q[(b * NS + st.idx) * NA + a] };
      } else { advance(1); RT.upd = null; }
      render(); } })]));
    if (mk.K[b] <= 0) { body.appendChild(el('p', { 'class': 'egp-say', text: T.dead })); return; }
    var cards = el('div', { 'class': 'egp-cards' });
    body.appendChild(cards);
    if (mk.typ[b] === 0) {
      body.appendChild(el('p', { 'class': 'egp-say', text: T.routineT + '. ' + T.rule }));
      cards.appendChild(card(T.target, pct(mk.mstar[b], 2), brl(mk.mstar[b] * F)));
      cards.appendChild(card(T.kappa, pct(mk.kappa[b], 2), brl(mk.kappa[b] * F)));
      cards.appendChild(card(T.beta, num(mk.beta[b], 2)));
      cards.appendChild(card(T.lam, num(mk.lam[b], 2)));
      cards.appendChild(card(T.asp, pct(mk.asp[b], 3)));
      cards.appendChild(card(T.earn, RT.w ? pct(RT.w.e[b], 3) : 'n/a'));
      body.appendChild(el('p', { 'class': 'egp-note', text: T.lastEv + ': ' + (RT.w ? T.ev[RT.w.ev[b]] : 'n/a') }));
    } else {
      var stn = stateNow(), h = stn.h, ridx = stn.riv, sidx = stn.idx, q = [], best = 0;
      for (var k = 0; k < NA; k++) { q.push(mk.Q[(b * NS + sidx) * NA + k]); if (q[k] > q[best]) best = k; }
      body.appendChild(el('p', { 'class': 'egp-say', text: T.learnerT + '. ' + T.qNote }));
      cards.appendChild(card(T.stH, h ? T.yes : T.no));
      cards.appendChild(card(T.stOwn, pct(mk.grid[mk.kprev[b]], 2)));
      cards.appendChild(card(T.stRiv, pct(mk.grid[ridx], 2)));
      if (RT.upd && RT.upd.b === b) {
        var u = RT.upd;
        body.appendChild(el('h4', { text: T.upd }));
        body.appendChild(table(T.updH, [[(u.st.h ? T.harvest + ', ' : '') + pct(mk.grid[u.st.own], 1) + ' / ' + pct(mk.grid[u.st.riv], 1), pct(mk.grid[u.a], 2),
          u.explored ? T.yes : T.no, pct(u.e, 3), num(u.before, 4), num(u.after, 4)]]));
        body.appendChild(el('p', { 'class': 'egp-note', text: T.updNote }));
      }
      var plotQ = el('div'); body.appendChild(plotQ);
      chart('q', plotQ, { type: 'bar', data: { labels: mk.grid.map(function (g) { return pct(g, 1); }),
        datasets: [{ label: 'Q', data: q, backgroundColor: q.map(function (_, k) { return k === best ? COL.learner : 'rgba(109,40,217,.3)'; }) }] },
        options: { plugins: { legend: { display: false }, title: { display: true, text: T.qT } }, scales: axes(T.margAx, T.qAx) } });
    }
    if (RT.hist.length < 2) { body.appendChild(el('p', { 'class': 'egp-note', text: T.noHist })); return; }
    var plot = el('div'); body.appendChild(plot);
    var lab = RT.hist.map(function (x) { return P.weeks[x.t]; });
    var ds = [line(T.margL, RT.hist.map(function (x) { return x.K[b] > 0 ? x.m[b] : null; }), mk.typ[b] === 1 ? COL.learner : COL.routine),
      line(T.earnL, RT.hist.map(function (x) { return x.K[b] > 0 ? x.e[b] : null; }), COL.obs, { borderDash: [4, 3] })];
    if (mk.typ[b] === 0) ds.push(line(T.aspL, RT.hist.map(function (x) { return x.asp[b]; }), COL.nash, { borderDash: [2, 2] }));
    chart('hist', plot, { type: 'line', data: { labels: lab, datasets: ds },
      options: { plugins: { title: { display: true, text: T.histT } }, scales: axes('', '', function (v) { return pct(v, 1); }) } });
  }

  // ------------------------------------------------------------ tab 3: selection over 2001-2025
  function tabSelection() {
    body.appendChild(el('p', { 'class': 'egp-say', text: T.selSay }));
    var out = el('div');
    body.appendChild(el('div', { 'class': 'egp-btns' }, [el('button', { type: 'button', 'class': 'main', text: T.runSel, onclick: function () { run(); } })]));
    body.appendChild(out);
    function run() {
      out.innerHTML = '';
      var k = kOf(P, S.learners), mk = makeMarket(k, S.seed), n = P.n, R = P.regions.length;
      warm(mk);
      var labY = [], size = [], labW = [], kap = [], mst = [], ex = 0, en = 0, prevK = Float64Array.from(mk.K), acc = acc0();
      for (var t = 0; t < P.F.length; t++) {
        var w = stepReal(mk, t), ls = 0, tot = 0;
        for (var b = 0; b < R * n; b++) {
          if (w.typ[b] === 1) ls += w.K[b];
          tot += w.K[b];
          if (prevK[b] > 0 && w.K[b] === 0) ex++;
          if (prevK[b] === 0 && w.K[b] > 0) en++;
        }
        prevK = Float64Array.from(w.K);
        if (t % 4 === 0) { labW.push(P.weeks[t]); size.push(tot > 0 ? ls / tot : null); }
        accAdd(acc, w, hAt(t));
        if (t % 52 === 51 || t === P.F.length - 1) {
          var sk = 0, sm = 0, c = 0;
          for (var b2 = 0; b2 < R * n; b2++) if (mk.K[b2] > 0 && mk.typ[b2] === 0) { sk += mk.kappa[b2]; sm += mk.mstar[b2]; c++; }
          labY.push(P.weeks[t].slice(0, 4)); kap.push(c ? sk / c : null); mst.push(c ? sm / c : null);
        }
      }
      var cards = el('div', { 'class': 'egp-cards' });
      cards.appendChild(card(T.deltaY, num(accDelta(acc), 2)));
      cards.appendChild(card(T.learnSize, pct(size[size.length - 1])));
      cards.appendChild(card(T.exits, String(ex)));
      cards.appendChild(card(T.entries, String(en)));
      out.appendChild(cards);
      var sp = el('div', { 'class': 'egp-split' }), a = el('div'), b3 = el('div');
      sp.appendChild(a); sp.appendChild(b3); out.appendChild(sp);
      chart('size', a, { type: 'line', data: { labels: labW, datasets: [line(T.learnSize, size, COL.learner)] },
        options: { plugins: { title: { display: true, text: T.sizeT } }, scales: axes('', '', function (v) { return pct(v, 0); }) } });
      var gap = P.nashGap;
      chart('kap', b3, { type: 'line', data: { labels: labY, datasets: [line(T.mstarL, mst, COL.routine), line(T.kapL, kap, COL.model),
        line(T.gapL, labY.map(function () { return gap; }), COL.nash, { borderDash: [6, 4] })] },
        options: { plugins: { title: { display: true, text: T.kapT } }, scales: axes('', '', function (v) { return pct(v, 1); }) } });
      out.appendChild(el('p', { 'class': 'egp-note', text: T.kapNote }));
    }
  }

  // ------------------------------------------------------------ tab 4: punishment
  function bestResponse(grid, m, K, A, mu, i) {
    var best = 0, bv = -Infinity;
    for (var a = 0; a < grid.length; a++) {
      var den = 1, ui = 0;
      for (var j = 0; j < m.length; j++) {
        if (K[j] <= 0) continue;
        var mj = j === i ? grid[a] : m[j], u = Math.exp(Math.log(K[j]) + A - mj / mu);
        den += u; if (j === i) ui = u;
      }
      var v = ui / den * grid[a];
      if (v > bv) { bv = v; best = a; }
    }
    return best;
  }
  function tabPunish() {
    var cfg = S.learners === 'one' ? 'one' : 'all', act = -1, r = 0;
    body.appendChild(el('p', { 'class': 'egp-say', text: T.punSay }));
    var ctls = el('div', { 'class': 'egp-ctls' });
    ctls.appendChild(ctl(T.punCfg, select([['all', T.punAll], ['one', T.punOne]], cfg, function (v) { cfg = v; })));
    ctls.appendChild(ctl(T.market, select(P.regions.map(function (x, k) { return [k, x.name]; }), 0, function (v) { r = +v; })));
    ctls.appendChild(ctl(T.punAct, select([[-1, T.bestDev]].concat(P.grid.map(function (g, k) { return [k, pct(g, 1)]; })), -1, function (v) { act = +v; })));
    body.appendChild(ctls);
    var out = el('div');
    body.appendChild(el('div', { 'class': 'egp-btns' }, [el('button', { type: 'button', 'class': 'main', text: T.punRun, onclick: function () { go(); } })]));
    body.appendChild(out);
    function go() {
      out.innerHTML = '';
      var k = cfg === 'one' ? 1 : P.n, mk = makeMarket(k, S.seed), n = P.n, mu = P.par[0], dh = P.par[1], W = 26, WU = 156;
      var hc = function (t) { return +P.harv[t % 52]; }, t0 = WU;
      while (hc(t0)) t0++;
      for (var t = 0; t < t0; t++) mk.step(1, hc(t), hc(t + 1), { learn: false, select: false });
      var A = (D.D0 + dh * hc(t0)) / mu;
      var m0 = Array.from(mk.mlast.slice(r * n, r * n + n)), K0 = Array.from(mk.K.slice(r * n, r * n + n));
      var a = act >= 0 ? act : bestResponse(mk.grid, m0, K0, A, mu, 0), base = mk.clone();
      var od = [], ob = [], rd = [], rb = [], lab = [];
      function riv(w, M) { var s = 0, c = 0; for (var j = 1; j < n; j++) if (M.K[r * n + j] > 0) { s += w.m[r * n + j]; c++; } return c ? s / c : null; }
      for (var j = 0; j < W; j++) {
        var tt = t0 + j, o = { learn: false, select: false };
        if (j === 0) o.force = { r: r, i: 0, a: a };
        var wd = mk.step(1, hc(tt), hc(tt + 1), o), wb = base.step(1, hc(tt), hc(tt + 1), { learn: false, select: false });
        od.push(wd.m[r * n]); ob.push(wb.m[r * n]); rd.push(riv(wd, mk)); rb.push(riv(wb, base)); lab.push(String(j));
      }
      function gap(x, y) { var s = 0, c = 0; for (var i = 1; i <= 8; i++) if (x[i] != null && y[i] != null && isFinite(x[i] - y[i])) { s += x[i] - y[i]; c++; } return c ? s / c : NaN; }
      if (od[0] === ob[0]) out.appendChild(el('p', { 'class': 'egp-say', text: T.noDev }));
      else out.appendChild(el('div', { 'class': 'egp-cards' }, [card(T.dPre, pct(gap(rd, rb), 2))]));
      var Aoff = D.D0 / mu, mN = E.nashMargin(n, Aoff, mu), mM = E.monopsonyMargin(n, Aoff, mu), dsh = { borderDash: [4, 3], pointRadius: 0 };
      chart('pun', out, { type: 'line', data: { labels: lab, datasets: [line(T.devL, od, COL.learner, { pointRadius: 2 }), line(T.devB, ob, COL.learner, dsh),
        line(T.rivL, rd, COL.routine, { pointRadius: 2 }), line(T.rivB, rb, COL.routine, dsh),
        line(T.nashL, lab.map(function () { return mN; }), COL.nash, { borderDash: [8, 4], pointRadius: 0 }), line(T.monoL, lab.map(function () { return mM; }), COL.mono, { borderDash: [8, 4], pointRadius: 0 })] },
        options: { plugins: { title: { display: true, text: T.punT } }, scales: axes(T.week, '', function (v) { return pct(v, 1); }) } });
      out.appendChild(el('p', { 'class': 'egp-note', text: T.punNote }));
    }
    go();
  }

  // ------------------------------------------------------------ tab 5: you are a buyer
  function tabYou() {
    body.appendChild(el('p', { 'class': 'egp-say', text: T.youSay }));
    var G = null, r = 0, years = [];
    for (var y = 2002; y <= 2025; y++) years.push([y, String(y)]);
    var y0 = 2020;
    var ctls = el('div', { 'class': 'egp-ctls' });
    ctls.appendChild(ctl(T.market, select(P.regions.map(function (x, k) { return [k, x.name]; }), 0, function (v) { r = +v; })));
    ctls.appendChild(ctl(T.start, select(years, y0, function (v) { y0 = +v; })));
    body.appendChild(ctls);
    var slider = el('input', { type: 'range', min: '0', max: '1000', step: '1', value: '200' }), outv = el('output');
    var game = el('div');
    body.appendChild(el('div', { 'class': 'egp-btns' }, [el('button', { type: 'button', 'class': 'main', text: T.youStart, onclick: function () { start(); } })]));
    body.appendChild(game);
    function mOf() { return (+slider.value / 1000) * P.grid[NA - 1] * 1.2; }
    function start() {
      var mk = makeMarket(kOf(P, S.learners), S.seed), t0 = yearIndex(y0);
      warm(mk);
      for (var t = 0; t < t0; t++) stepReal(mk, t);
      G = { mk: mk, t: t0, i: P.n - 1, me: 0, riv: 0, lab: [], you: [], best: [], net: [], out: false };
      draw();
    }
    function play(k) {
      for (var j = 0; j < k && !G.out && G.t < P.F.length; j++) {
        var t = G.t, n = P.n, b = r * n + G.i, w = stepReal(G.mk, t, { human: { r: r, i: G.i, m: mOf() } }), F = P.F[t];
        var bestBid = -Infinity, re = 0, rc = 0;
        for (var i = 0; i < n; i++) if (i !== G.i && w.K[r * n + i] > 0) { bestBid = Math.max(bestBid, w.N[r] - w.m[r * n + i] * F); re += w.e[r * n + i]; rc++; }
        G.me += 100 * w.e[b] * F; G.riv += rc ? 100 * re / rc * F : 0;
        G.lab.push(P.weeks[t]); G.you.push(w.N[r] - w.m[b] * F); G.best.push(isFinite(bestBid) ? bestBid : null); G.net.push(w.N[r]);
        G.w = w; G.t++;
        if (w.K[b] <= 0) G.out = true;
      }
      draw();
    }
    function draw() {
      game.innerHTML = '';
      if (!G) return;
      var n = P.n, b = r * n + G.i, w = G.w, F = P.F[Math.min(G.t, P.F.length - 1)];
      outv.textContent = brl(mOf() * F);
      slider.oninput = function () { outv.textContent = brl(mOf() * F); };
      game.appendChild(el('div', { 'class': 'egp-ctls' }, [ctl(T.yourM, slider, outv)]));
      var btns = el('div', { 'class': 'egp-btns' }, [
        el('button', { type: 'button', 'class': 'main', text: T.next, onclick: function () { play(1); } }),
        el('button', { type: 'button', text: '4', onclick: function () { play(4); } }),
        el('button', { type: 'button', text: T.matchBest, onclick: function () {
          if (!w) return;
          var lo = Infinity; for (var i = 0; i < n; i++) if (i !== G.i && w.K[r * n + i] > 0) lo = Math.min(lo, w.m[r * n + i]);
          if (isFinite(lo)) slider.value = String(Math.round(1000 * lo / (P.grid[NA - 1] * 1.2)));
          outv.textContent = brl(mOf() * F);
        } })]);
      if (G.out) Array.prototype.forEach.call(btns.children, function (x) { x.disabled = true; });
      game.appendChild(btns);
      if (G.out) game.appendChild(el('p', { 'class': 'egp-err', text: T.out }));
      var cards = el('div', { 'class': 'egp-cards' });
      cards.appendChild(card(T.week, P.weeks[Math.max(G.t - 1, 0)]));
      if (w) {
        cards.appendChild(card(T.netbL, brl(w.N[r])));
        cards.appendChild(card(T.yourBid, brl(G.you[G.you.length - 1])));
        cards.appendChild(card(T.rivBid, brl(G.best[G.best.length - 1])));
        cards.appendChild(card(T.yourShare, pct(w.s[b])));
        cards.appendChild(card(T.yourK, num(w.K[b], 2)));
      }
      cards.appendChild(card(T.yourEarn, brl(G.me), T.perBags));
      cards.appendChild(card(T.rivEarn, brl(G.riv), T.perBags));
      game.appendChild(cards);
      if (G.lab.length > 1) {
        var plot = el('div'); game.appendChild(plot);
        chart('you', plot, { type: 'line', data: { labels: G.lab, datasets: [line(T.youL, G.you, COL.you), line(T.bestRivL, G.best, COL.routine), line(T.netbL, G.net, COL.obs, { borderDash: [5, 3] })] },
          options: { plugins: { title: { display: true, text: T.youT2 } }, scales: axes('', '', function (v) { return brl(v); }) } });
      }
    }
  }

  // ------------------------------------------------------------ tab 6: model against data
  function tabData() {
    var Rz = D.results[S.product], names = Object.keys(T.momNames);
    var rows = names.map(function (k) {
      var o = Rz.observed.fit, s = Rz.sim_fit[k], o2 = Rz.observed.test, s2 = Rz.sim_test[k];
      return [T.momNames[k], num(o.moments[k], 4), num(s, 4), num((s - o.moments[k]) / o.sd[k], 1),
        num(o2.moments[k], 4), num(s2, 4), num((s2 - o2.moments[k]) / o2.sd[k], 1)];
    });
    body.appendChild(el('h4', { text: T.momT + ' (N = ' + Rz.best_n + ')' }));
    body.appendChild(table(T.momH, rows));
    body.appendChild(el('p', { 'class': 'egp-note', text: T.momNote }));
    body.appendChild(el('h4', { text: T.fitT }));
    body.appendChild(table(T.fitH, Rz.fits.map(function (f) {
      var th = f.theta; return [String(f.n), num(f.J, 2), num(th.c0, 3), num(th.phi, 4), num(th.mu, 4), num(th.dh, 3), num(th.rho_z, 2), num(th.sigz, 3)];
    })));
    body.appendChild(el('h4', { text: T.e1T }));
    body.appendChild(table(T.e1H, Rz.e1.map(function (x) {
      return [x.learners + ' / ' + Rz.best_n, num(x.delta, 2), num(x.delta_harvest, 2), num(x.delta_off, 2), num(x.profit_to_nash, 2), pct(x.rb, 2), pct(x.learner_size_end, 0), pct(x.converged_share, 0)];
    })));
    body.appendChild(el('p', { 'class': 'egp-note', text: T.e1Note }));
    var C = D.calvano;
    body.appendChild(el('p', { 'class': 'egp-note', text: fill(T.calv, { m: num(C.delta_mean, 2), k: C.runs, a: num(C.delta_min, 2), b: num(C.delta_max, 2) }) }));
    body.appendChild(el('h4', { text: T.e4T }));
    var epN = Object.keys(Rz.e4.episodes), ep = epN[0], holder = el('div');
    body.appendChild(el('div', { 'class': 'egp-ctls' }, [ctl(T.episode, select(epN.map(function (x) { return [x, T.eps[x] || x]; }), ep, function (v) { ep = v; drawEp(); }))]));
    body.appendChild(holder);
    function drawEp() {
      holder.innerHTML = '';
      var e = Rz.e4.episodes[ep];
      chart('ep', holder, { type: 'line', data: { labels: e.weeks, datasets: [line(T.obsL, e.observed, COL.obs, { borderDash: [5, 3] }),
        line(T.routinesL, e.routines, COL.routine), line(T.learnersL, e.learners, COL.learner)] },
        options: { plugins: { title: { display: true, text: T.e4T + ': ' + (T.eps[ep] || ep) } }, scales: axes('', '', function (v) { return pct(v, 0); }) } });
    }
    drawEp();
    body.appendChild(el('p', { 'class': 'egp-note', text: fill(T.corr, { r: num(Rz.e4.corr_level.routines, 2), l: num(Rz.e4.corr_level.learners, 2) }) }));
    body.appendChild(el('h4', { text: T.e5T }));
    body.appendChild(table(T.e5H, Rz.e5.map(function (x) { return [T.e5k[x.buyers], T.e5c[x.case], pct(x.rb, 2), pct(x.harvest_gap, 2), pct(x.rb_far, 2)]; })));
  }

  // ------------------------------------------------------------ start
  root.textContent = T.loading;
  fetch(root.getAttribute('data-src')).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (d) {
    D = d; build(); setProduct(); render();
  }).catch(function (e) { if (window.console) console.error(e); root.textContent = T.failed; });
})();
