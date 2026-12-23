/* Incremental v0.9.0 scan/candidate/progress strings, loaded after i18n-more.js. */
(function () {
  var EXTRA = {
    "zh-CN": {
      "button.scan": "扫描",
      "field.styleMode": "页面输出方式",
      "style.complete": "完整离线网页（保留同源样式与图片）",
      "style.reader": "纯净阅读（正文＋居中阅读模板）",
      "hint.styleMode": "完整离线：保留同源 CSS/图片并中和原站布局；纯净阅读：只导出正文核心。",
      "hint.startFlow": "填写 URL 与保存位置，点“扫描”查看估算和候选；确认勾选后点“开始”才抓取。扫描不下载全量资源。",
      "hint.confirmFlow": "扫描完成。可取消部分候选页面/资源，确认后点“开始”才会全量抓取、清洗、导出。",
      "toast.scanFirst": "请先点“扫描”，查看候选并确认后再开始。",
      "toast.prescanDone": "扫描完成，已列出候选；确认勾选后点击“开始”。",
      "candidate.pages": "候选页面（来自有限样本，未列出的页面抓取时自动纳入）",
      "candidate.resources": "候选资源（同源样式/图片；扫描阶段不下载）",
      "candidate.page": "页面",
      "candidate.resource": "资源",
      "candidate.kind.stylesheet": "样式表",
      "candidate.kind.image": "图片",
      "candidate.noPages": "样本中没有可列出的候选页面。",
      "candidate.noResources": "样本中没有可列出的候选资源。",
      "candidate.selected": "已选 {n}/{total}",
      "candidate.all": "全选",
      "candidate.none": "取消全选",
      "candidate.hint": "入口页固定保留；取消勾选的候选不会抓取/下载。资源清单来自样本，抓取时可能还发现新的同源资源。",
      "phase.scan": "扫描中",
      "phase.wait": "等待限速",
      "phase.crawl": "抓取中",
      "phase.clean": "清洗中",
      "phase.assets": "整理同源资源",
      "phase.export": "导出中",
      "phase.hash": "计算 SHA-256",
      "phase.done": "已完成",
      "phase.stopped": "已停止",
      "phase.error": "失败",
      "phase.interrupted": "上次会话中断（重新开始将从头抓取）",
      "progress.done": "已完成",
      "progress.pausedSession": "已暂停（仅当前会话可继续）",
      "progress.interrupted": "仅保留记录；重试将从头抓取",
      "help.body": "1. 点击底部“新建任务 / 下载完整包”，填写 URL、保存位置、任务名、ZIP/文件夹、内容格式与输出方式。\n2. 点击“扫描”：后台有限样本探测，显示预计页数、体积、耗时与候选页面/资源。\n3. 可取消部分候选勾选，点“开始”才全量抓取；右上角进度会显示抓取/等待限速/清洗/导出/哈希与当前 URL。\n4. 支持暂停（仅当前会话可继续）、继续、全部停止、重试；任务记录会保存，重启后中断的任务需从头开始。\n5. 完成后在详情中查看生成文件清单、SHA-256 与预期哈希比对结果。\n6. 高级设置可改路径前缀、深度、页数、间隔与预期 SHA-256；底部按钮可批量管理任务。"
    },
    "zh-TW": {
      "button.scan": "掃描",
      "field.styleMode": "頁面輸出方式",
      "style.complete": "完整離線網頁（保留同源樣式與圖片）",
      "style.reader": "純淨閱讀（正文＋置中閱讀範本）",
      "hint.styleMode": "完整離線：保留同源 CSS/圖片並中和原站版面；純淨閱讀：只匯出正文核心。",
      "hint.startFlow": "填寫 URL 與儲存位置，點「掃描」查看估算和候選；確認勾選後點「開始」才抓取。掃描不下載全量資源。",
      "hint.confirmFlow": "掃描完成。可取消部分候選頁面/資源，確認後點「開始」才會全量抓取、清洗、匯出。",
      "toast.scanFirst": "請先點「掃描」，查看候選並確認後再開始。",
      "toast.prescanDone": "掃描完成，已列出候選；確認勾選後點擊「開始」。",
      "candidate.pages": "候選頁面（來自有限樣本，未列出的頁面抓取時自動納入）",
      "candidate.resources": "候選資源（同源樣式/圖片；掃描階段不下載）",
      "candidate.page": "頁面",
      "candidate.resource": "資源",
      "candidate.kind.stylesheet": "樣式表",
      "candidate.kind.image": "圖片",
      "candidate.noPages": "樣本中沒有可列出的候選頁面。",
      "candidate.noResources": "樣本中沒有可列出的候選資源。",
      "candidate.selected": "已選 {n}/{total}",
      "candidate.all": "全選",
      "candidate.none": "取消全選",
      "candidate.hint": "入口頁固定保留；取消勾選的候選不會抓取/下載。資源清單來自樣本，抓取時可能還發現新的同源資源。",
      "phase.scan": "掃描中",
      "phase.wait": "等待限速",
      "phase.crawl": "抓取中",
      "phase.clean": "清洗中",
      "phase.assets": "整理同源資源",
      "phase.export": "匯出中",
      "phase.hash": "計算 SHA-256",
      "phase.done": "已完成",
      "phase.stopped": "已停止",
      "phase.error": "失敗",
      "phase.interrupted": "上次工作階段中斷（重新開始將從頭抓取）",
      "progress.done": "已完成",
      "progress.pausedSession": "已暫停（僅目前工作階段可繼續）",
      "progress.interrupted": "僅保留記錄；重試將從頭抓取"
    },
    "en-US": {
      "button.scan": "Scan",
      "field.styleMode": "Page output mode",
      "style.complete": "Complete offline page (same-origin styles + images)",
      "style.reader": "Clean reader (main content + centered template)",
      "hint.styleMode": "Complete offline: keeps same-origin CSS/images and neutralises the original layout. Clean reader: exports the main content only.",
      "hint.startFlow": "Enter a URL and save location, then click Scan for estimates and candidates. Nothing is crawled until you confirm the selection and click Start.",
      "hint.confirmFlow": "Scan complete. Uncheck pages/resources you do not want, then click Start to crawl, clean and export.",
      "toast.scanFirst": "Click Scan first, review the candidates, then click Start.",
      "toast.prescanDone": "Scan complete. Review the candidates, then click Start.",
      "candidate.pages": "Candidate pages (from the bounded sample; later discoveries are included automatically)",
      "candidate.resources": "Candidate resources (same-origin CSS/images; not downloaded during scan)",
      "candidate.page": "Page",
      "candidate.resource": "Resource",
      "candidate.kind.stylesheet": "Stylesheet",
      "candidate.kind.image": "Image",
      "candidate.noPages": "No candidate pages were found in the sample.",
      "candidate.noResources": "No candidate resources were found in the sample.",
      "candidate.selected": "{n}/{total} selected",
      "candidate.all": "Select all",
      "candidate.none": "Clear all",
      "candidate.hint": "The entry page is always kept. Unchecked candidates are not crawled or downloaded. The resource list comes from the sample; more same-origin resources may be found during the crawl.",
      "phase.scan": "Scanning",
      "phase.wait": "Waiting for rate limit",
      "phase.crawl": "Crawling",
      "phase.clean": "Cleaning",
      "phase.assets": "Collecting same-origin assets",
      "phase.export": "Exporting",
      "phase.hash": "Computing SHA-256",
      "phase.done": "Done",
      "phase.stopped": "Stopped",
      "phase.error": "Failed",
      "phase.interrupted": "Interrupted in a previous session (starting again crawls from scratch)",
      "progress.done": "Done",
      "progress.pausedSession": "Paused (only resumable in this session)",
      "progress.interrupted": "Record kept only; retry crawls from scratch",
      "help.body": "1. Click New task / Download full pack and fill in URL, save location, task name, ZIP/folder, content format and output mode.\n2. Click Scan: a bounded background sample shows estimated pages, size, time and candidate pages/resources.\n3. Uncheck any candidates you do not want; click Start to perform the full crawl. The progress line shows crawling/rate-limit wait/cleaning/export/hash and the current URL.\n4. Pause (resumable only in this session), Resume, Stop all and Retry are available; task history persists, but interrupted jobs restart from scratch.\n5. After completion, Details shows generated files, SHA-256 and expected-hash comparison.\n6. Advanced options: path prefix, depth, page limit, interval and expected SHA-256."
    },
    "ja-JP": {
      "button.scan": "スキャン",
      "field.styleMode": "ページ出力方式",
      "style.complete": "完全オフラインページ（同一オリジンのスタイルと画像を保持）",
      "style.reader": "クリーンリーダー（本文＋中央寄せテンプレート）",
      "hint.styleMode": "完全オフライン：同一オリジン CSS/画像を保持し、元サイトのレイアウトを打ち消します。クリーンリーダー：本文のみを書き出します。",
      "hint.startFlow": "URL と保存先を入力して「スキャン」を押すと推定値と候補が表示されます。候補を確認して「開始」を押すまでクロールは始まりません。",
      "hint.confirmFlow": "スキャン完了。不要なページ/リソースのチェックを外し、「開始」でクロール・整理・書き出しを行います。",
      "toast.scanFirst": "先に「スキャン」を押し、候補を確認してから「開始」してください。",
      "toast.prescanDone": "スキャン完了。候補を確認したら「開始」を押してください。",
      "candidate.pages": "候補ページ（限られたサンプルから。未掲載のページもクロール時に自動で追加）",
      "candidate.resources": "候補リソース（同一オリジンの CSS/画像。スキャンではダウンロードしません）",
      "candidate.page": "ページ",
      "candidate.resource": "リソース",
      "candidate.kind.stylesheet": "スタイルシート",
      "candidate.kind.image": "画像",
      "candidate.noPages": "サンプルに候補ページはありません。",
      "candidate.noResources": "サンプルに候補リソースはありません。",
      "candidate.selected": "{n}/{total} 選択",
      "candidate.all": "すべて選択",
      "candidate.none": "選択解除",
      "candidate.hint": "入口ページは常に保持されます。チェックを外した候補は取得/ダウンロードされません。リソース一覧はサンプル由来のため、クロール時に追加の同一オリジンリソースが見つかることがあります。",
      "phase.scan": "スキャン中",
      "phase.wait": "レート制限待機中",
      "phase.crawl": "クロール中",
      "phase.clean": "本文を整理中",
      "phase.assets": "同一オリジンのリソースを収集中",
      "phase.export": "書き出し中",
      "phase.hash": "SHA-256 を計算中",
      "phase.done": "完了",
      "phase.stopped": "停止",
      "phase.error": "失敗",
      "phase.interrupted": "前回のセッションで中断（再開すると最初から取得）",
      "progress.done": "完了",
      "progress.pausedSession": "一時停止中（このセッション内のみ再開可能）",
      "progress.interrupted": "記録のみ保持。再試行は最初から取得します",
      "help.body": "1. 「新しいタスク / 完全パッケージをダウンロード」で URL、保存先、タスク名、ZIP/フォルダ、内容形式、出力方式を入力します。\n2. 「スキャン」を押すと、バックグラウンドの限られたサンプルから推定ページ数・サイズ・時間・候補ページ/リソースが表示されます。\n3. 不要な候補のチェックを外し、「開始」で本クロールを実行します。進捗にはクロール中・レート制限待機・クリーン・書き出し・ハッシュ・現在 URL が表示されます。\n4. 一時停止（このセッション内のみ再開可）、再開、すべて停止、再試行が可能です。タスク履歴は保存されますが、中断したタスクは最初から再取得します。\n5. 完了後は詳細で生成ファイル一覧、SHA-256、期待ハッシュとの比較を確認できます。\n6. 詳細設定ではパス接頭辞、深さ、ページ数上限、間隔、期待 SHA-256 を変更できます。"
    },
    "ko-KR": {
      "button.scan": "스캔",
      "field.styleMode": "페이지 출력 방식",
      "style.complete": "완전 오프라인 페이지(동일 출처 스타일·이미지 유지)",
      "style.reader": "클린 리더(본문＋가운데 정렬 템플릿)",
      "hint.styleMode": "완전 오프라인: 동일 출처 CSS/이미지를 유지하고 원본 레이아웃을 무효화합니다. 클린 리더: 본문만 내보냅니다.",
      "hint.startFlow": "URL과 저장 위치를 입력하고 스캔을 누르면 예상치와 후보가 표시됩니다. 후보를 확인하고 시작을 눌러야 실제 크롤링이 시작됩니다.",
      "hint.confirmFlow": "스캔 완료. 원하지 않는 페이지/리소스의 체크를 해제한 뒤 시작을 누르면 크롤링·정리·내보내기가 진행됩니다.",
      "toast.scanFirst": "먼저 스캔을 눌러 후보를 확인한 뒤 시작하세요.",
      "toast.prescanDone": "스캔 완료. 후보를 확인한 뒤 시작을 누르세요.",
      "candidate.pages": "후보 페이지(제한된 샘플 기준, 목록에 없는 페이지는 크롤링 시 자동 포함)",
      "candidate.resources": "후보 리소스(동일 출처 CSS/이미지, 스캔 중에는 다운로드하지 않음)",
      "candidate.page": "페이지",
      "candidate.resource": "리소스",
      "candidate.kind.stylesheet": "스타일시트",
      "candidate.kind.image": "이미지",
      "candidate.noPages": "샘플에 표시할 후보 페이지가 없습니다.",
      "candidate.noResources": "샘플에 표시할 후보 리소스가 없습니다.",
      "candidate.selected": "{n}/{total} 선택",
      "candidate.all": "전체 선택",
      "candidate.none": "전체 해제",
      "candidate.hint": "시작 페이지는 항상 유지됩니다. 체크 해제한 후보는 크롤링/다운로드하지 않습니다. 리소스 목록은 샘플에서 나온 것이며 크롤링 중 새 동일 출처 리소스가 발견될 수 있습니다.",
      "phase.scan": "스캔 중",
      "phase.wait": "속도 제한 대기 중",
      "phase.crawl": "크롤링 중",
      "phase.clean": "본문 정리 중",
      "phase.assets": "동일 출처 리소스 수집 중",
      "phase.export": "내보내는 중",
      "phase.hash": "SHA-256 계산 중",
      "phase.done": "완료",
      "phase.stopped": "중지됨",
      "phase.error": "실패",
      "phase.interrupted": "이전 세션에서 중단(다시 시작하면 처음부터 크롤링)",
      "progress.done": "완료",
      "progress.pausedSession": "일시정지(현재 세션에서만 계속 가능)",
      "progress.interrupted": "기록만 보존. 재시도 시 처음부터 크롤링",
      "help.body": "1. 새 작업 / 전체 패키지 다운로드를 눌러 URL, 저장 위치, 작업 이름, ZIP/폴더, 콘텐츠 형식, 출력 방식을 입력하세요.\n2. 스캔을 누르면 백그라운드의 제한된 샘플로 예상 페이지 수·크기·시간과 후보 페이지/리소스가 표시됩니다.\n3. 원하지 않는 후보의 체크를 해제하고 시작을 누르면 실제 크롤링이 실행됩니다. 진행 상태에는 크롤링·속도 제한 대기·정리·내보내기·해시·현재 URL이 표시됩니다.\n4. 일시정지(이번 세션에서만 계속 가능), 계속, 전체 중지, 재시도를 지원합니다. 작업 기록은 저장되지만 중단된 작업은 처음부터 다시 크롤링합니다.\n5. 완료 후 세부정보에서 생성된 파일 목록, SHA-256, 예상 해시 비교 결과를 확인하세요.\n6. 고급 설정에서 경로 접두사, 깊이, 페이지 수, 간격, 예상 SHA-256을 바꿀 수 있습니다."
    },
    "fr-FR": {
      "button.scan": "Analyser",
      "field.styleMode": "Mode de sortie de la page",
      "style.complete": "Page hors ligne complète (styles et images de même origine)",
      "style.reader": "Lecture épurée (contenu principal + modèle centré)",
      "hint.styleMode": "Hors ligne complet : conserve CSS/images de même origine et neutralise la mise en page d’origine. Lecture épurée : exporte uniquement le contenu principal.",
      "hint.startFlow": "Saisissez une URL et un dossier, puis cliquez sur Analyser pour voir l’estimation et les candidats. Rien n’est téléchargé avant confirmation et clic sur Démarrer.",
      "hint.confirmFlow": "Analyse terminée. Décochez les pages/ressources non souhaitées, puis cliquez sur Démarrer pour explorer, nettoyer et exporter.",
      "toast.scanFirst": "Cliquez d’abord sur Analyser, vérifiez les candidats, puis sur Démarrer.",
      "toast.prescanDone": "Analyse terminée. Vérifiez les candidats puis cliquez sur Démarrer.",
      "candidate.pages": "Pages candidates (échantillon limité ; les pages découvertes plus tard sont incluses automatiquement)",
      "candidate.resources": "Ressources candidates (CSS/images de même origine ; non téléchargées pendant l’analyse)",
      "candidate.page": "Page",
      "candidate.resource": "Ressource",
      "candidate.kind.stylesheet": "Feuille de style",
      "candidate.kind.image": "Image",
      "candidate.noPages": "Aucune page candidate dans l’échantillon.",
      "candidate.noResources": "Aucune ressource candidate dans l’échantillon.",
      "candidate.selected": "{n}/{total} sélectionnés",
      "candidate.all": "Tout sélectionner",
      "candidate.none": "Tout désélectionner",
      "candidate.hint": "La page d’entrée est toujours conservée. Les candidats décochés ne sont pas explorés/téléchargés. La liste des ressources vient de l’échantillon ; d’autres ressources de même origine peuvent être découvertes pendant l’exploration.",
      "phase.scan": "Analyse en cours",
      "phase.wait": "Attente de la limitation de débit",
      "phase.crawl": "Exploration en cours",
      "phase.clean": "Nettoyage du contenu",
      "phase.assets": "Collecte des ressources de même origine",
      "phase.export": "Export en cours",
      "phase.hash": "Calcul du SHA-256",
      "phase.done": "Terminé",
      "phase.stopped": "Arrêté",
      "phase.error": "Échec",
      "phase.interrupted": "Interrompu lors d’une session précédente (relancer repart de zéro)",
      "progress.done": "Terminé",
      "progress.pausedSession": "En pause (reprise possible uniquement dans cette session)",
      "progress.interrupted": "Enregistrement conservé ; réessayer repart de zéro",
      "help.body": "1. Cliquez sur Nouvelle tâche / Télécharger le paquet complet, puis saisissez l’URL, le dossier, le nom, ZIP/dossier, le format de contenu et le mode de sortie.\n2. Cliquez sur Analyser : un échantillon limité en arrière-plan affiche les pages, la taille et la durée estimées, ainsi que les pages/ressources candidates.\n3. Décochez les candidats non souhaités, puis cliquez sur Démarrer pour lancer l’exploration complète. La progression indique exploration, attente de limitation, nettoyage, export, hachage et URL courante.\n4. Pause (reprise uniquement dans cette session), Reprendre, Tout arrêter et Réessayer sont disponibles. L’historique est conservé, mais une tâche interrompue repart de zéro.\n5. Après la fin, Détails affiche les fichiers générés, le SHA-256 et la comparaison avec le hachage attendu.\n6. Les options avancées permettent de régler préfixe de chemin, profondeur, nombre de pages, intervalle et SHA-256 attendu."
    },
    "de-DE": {
      "button.scan": "Vorscan",
      "field.styleMode": "Seiten-Ausgabemodus",
      "style.complete": "Vollständige Offline-Seite (gleiche Herkunft: Styles + Bilder)",
      "style.reader": "Lesemodus (Hauptinhalt + zentrierte Vorlage)",
      "hint.styleMode": "Vollständig offline: behält CSS/Bilder gleicher Herkunft und neutralisiert das Originallayout. Lesemodus: exportiert nur den Hauptinhalt.",
      "hint.startFlow": "URL und Speicherort eingeben, dann Vorscan klicken, um Schätzung und Kandidaten zu sehen. Erst nach Bestätigung und Klick auf Start wird geladen.",
      "hint.confirmFlow": "Vorscan abgeschlossen. Nicht gewünschte Seiten/Ressourcen abwählen, dann mit Start crawlen, bereinigen und exportieren.",
      "toast.scanFirst": "Zuerst Vorscan klicken, Kandidaten prüfen und dann Start.",
      "toast.prescanDone": "Vorscan abgeschlossen. Kandidaten prüfen und dann Start klicken.",
      "candidate.pages": "Kandidatenseiten (aus kleiner Stichprobe; später gefundene Seiten werden automatisch einbezogen)",
      "candidate.resources": "Kandidatenressourcen (CSS/Bilder gleicher Herkunft; werden beim Vorscan nicht geladen)",
      "candidate.page": "Seite",
      "candidate.resource": "Ressource",
      "candidate.kind.stylesheet": "Stylesheet",
      "candidate.kind.image": "Bild",
      "candidate.noPages": "Keine Kandidatenseiten in der Stichprobe.",
      "candidate.noResources": "Keine Kandidatenressourcen in der Stichprobe.",
      "candidate.selected": "{n}/{total} ausgewählt",
      "candidate.all": "Alle auswählen",
      "candidate.none": "Auswahl aufheben",
      "candidate.hint": "Die Einstiegsseite bleibt immer erhalten. Abgewählte Kandidaten werden nicht geladen. Die Ressourcenliste stammt aus der Stichprobe; beim Crawl können weitere Ressourcen gleicher Herkunft gefunden werden.",
      "phase.scan": "Vorscan läuft",
      "phase.wait": "Warten auf Ratenbegrenzung",
      "phase.crawl": "Wird geladen",
      "phase.clean": "Inhalt wird bereinigt",
      "phase.assets": "Ressourcen gleicher Herkunft werden gesammelt",
      "phase.export": "Export läuft",
      "phase.hash": "SHA-256 wird berechnet",
      "phase.done": "Fertig",
      "phase.stopped": "Gestoppt",
      "phase.error": "Fehlgeschlagen",
      "phase.interrupted": "In früherer Sitzung unterbrochen (Neustart beginnt von vorn)",
      "progress.done": "Fertig",
      "progress.pausedSession": "Pausiert (Fortsetzen nur in dieser Sitzung)",
      "progress.interrupted": "Nur Eintrag erhalten; Wiederholen beginnt von vorn",
      "help.body": "1. „Neue Aufgabe / Gesamtpaket herunterladen“ klicken und URL, Speicherort, Aufgabenname, ZIP/Ordner, Inhaltsformat und Ausgabemodus eingeben.\n2. „Vorscan“ klicken: eine begrenzte Hintergrund-Stichprobe zeigt geschätzte Seiten, Größe, Dauer sowie Kandidatenseiten/-ressourcen.\n3. Nicht gewünschte Kandidaten abwählen, dann „Start“ für den vollständigen Crawl klicken. Der Fortschritt zeigt Crawl, Warten auf Ratenbegrenzung, Bereinigung, Export, Hashing und aktuelle URL.\n4. Pause (Fortsetzen nur in dieser Sitzung), Fortsetzen, Alle stoppen und Erneut versuchen sind verfügbar. Der Verlauf bleibt erhalten, unterbrochene Aufgaben starten jedoch von vorn.\n5. Nach Abschluss zeigt Details die erzeugten Dateien, SHA-256 und den Vergleich mit dem erwarteten Hash.\n6. Erweiterte Optionen: Pfadpräfix, Tiefe, Seitenlimit, Intervall und erwarteter SHA-256."
    },
    "es-ES": {
      "button.scan": "Escanear",
      "field.styleMode": "Modo de salida de la página",
      "style.complete": "Página sin conexión completa (estilos e imágenes del mismo origen)",
      "style.reader": "Lectura limpia (contenido principal + plantilla centrada)",
      "hint.styleMode": "Sin conexión completa: conserva CSS/imágenes del mismo origen y neutraliza el diseño original. Lectura limpia: exporta solo el contenido principal.",
      "hint.startFlow": "Escribe una URL y una carpeta, pulsa Escanear para ver estimaciones y candidatos. No se descarga nada hasta confirmar y pulsar Iniciar.",
      "hint.confirmFlow": "Escaneo terminado. Desmarca páginas/recursos que no quieras y pulsa Iniciar para rastrear, limpiar y exportar.",
      "toast.scanFirst": "Pulsa primero Escanear, revisa los candidatos y luego Iniciar.",
      "toast.prescanDone": "Escaneo terminado. Revisa los candidatos y pulsa Iniciar.",
      "candidate.pages": "Páginas candidatas (de la muestra limitada; las páginas descubiertas después se incluyen automáticamente)",
      "candidate.resources": "Recursos candidatos (CSS/imágenes del mismo origen; no se descargan durante el escaneo)",
      "candidate.page": "Página",
      "candidate.resource": "Recurso",
      "candidate.kind.stylesheet": "Hoja de estilo",
      "candidate.kind.image": "Imagen",
      "candidate.noPages": "No hay páginas candidatas en la muestra.",
      "candidate.noResources": "No hay recursos candidatos en la muestra.",
      "candidate.selected": "{n}/{total} seleccionados",
      "candidate.all": "Seleccionar todo",
      "candidate.none": "Quitar selección",
      "candidate.hint": "La página de entrada siempre se conserva. Los candidatos desmarcados no se rastrean ni descargan. La lista de recursos procede de la muestra; durante el rastreo pueden aparecer más recursos del mismo origen.",
      "phase.scan": "Escaneando",
      "phase.wait": "Esperando límite de velocidad",
      "phase.crawl": "Rastreando",
      "phase.clean": "Limpiando",
      "phase.assets": "Recopilando recursos del mismo origen",
      "phase.export": "Exportando",
      "phase.hash": "Calculando SHA-256",
      "phase.done": "Terminado",
      "phase.stopped": "Detenido",
      "phase.error": "Error",
      "phase.interrupted": "Interrumpido en una sesión anterior (reiniciar rastrea desde cero)",
      "progress.done": "Terminado",
      "progress.pausedSession": "En pausa (solo reanudable en esta sesión)",
      "progress.interrupted": "Solo se conserva el registro; reintentar rastrea desde cero",
      "help.body": "1. Pulsa Nueva tarea / Descargar paquete completo e indica URL, carpeta, nombre de tarea, ZIP/carpeta, formato de contenido y modo de salida.\n2. Pulsa Escanear: una muestra limitada en segundo plano muestra páginas, tamaño y tiempo estimados, además de páginas/recursos candidatos.\n3. Desmarca los candidatos que no quieras y pulsa Iniciar para rastrear de verdad. El progreso muestra rastreo, espera por límite de velocidad, limpieza, exportación, hash y URL actual.\n4. Puedes Pausar (solo reanudable en esta sesión), Reanudar, Detener todo y Reintentar. El historial se guarda, pero una tarea interrumpida se rastrea desde cero.\n5. Al terminar, Detalles muestra los archivos generados, el SHA-256 y la comparación con el hash esperado.\n6. En Opciones avanzadas puedes cambiar prefijo de ruta, profundidad, límite de páginas, intervalo y SHA-256 esperado."
    },
    "ru-RU": {
      "button.scan": "Сканировать",
      "field.styleMode": "Режим вывода страницы",
      "style.complete": "Полная офлайн-страница (стили и изображения того же источника)",
      "style.reader": "Чистое чтение (основной текст + центрированный шаблон)",
      "hint.styleMode": "Полная офлайн-версия: сохраняет CSS/изображения того же источника и нейтрализует исходную вёрстку. Чистое чтение: экспортирует только основной текст.",
      "hint.startFlow": "Укажите URL и папку, нажмите «Сканировать», чтобы увидеть оценку и кандидатов. Загрузка начнётся только после подтверждения и нажатия «Начать».",
      "hint.confirmFlow": "Сканирование завершено. Снимите ненужные страницы/ресурсы и нажмите «Начать» для обхода, очистки и экспорта.",
      "toast.scanFirst": "Сначала нажмите «Сканировать», проверьте кандидатов, затем «Начать».",
      "toast.prescanDone": "Сканирование завершено. Проверьте кандидатов и нажмите «Начать».",
      "candidate.pages": "Страницы-кандидаты (из ограниченной выборки; новые страницы будут добавлены автоматически)",
      "candidate.resources": "Ресурсы-кандидаты (CSS/изображения того же источника; не загружаются при сканировании)",
      "candidate.page": "Страница",
      "candidate.resource": "Ресурс",
      "candidate.kind.stylesheet": "Таблица стилей",
      "candidate.kind.image": "Изображение",
      "candidate.noPages": "В выборке нет страниц-кандидатов.",
      "candidate.noResources": "В выборке нет ресурсов-кандидатов.",
      "candidate.selected": "Выбрано {n}/{total}",
      "candidate.all": "Выбрать все",
      "candidate.none": "Снять выбор",
      "candidate.hint": "Начальная страница всегда сохраняется. Отмеченные кандидаты не обходятся и не загружаются. Список ресурсов взят из выборки; при обходе могут найтись новые ресурсы того же источника.",
      "phase.scan": "Сканирование",
      "phase.wait": "Ожидание ограничения скорости",
      "phase.crawl": "Обход страниц",
      "phase.clean": "Очистка содержимого",
      "phase.assets": "Сбор ресурсов того же источника",
      "phase.export": "Экспорт",
      "phase.hash": "Вычисление SHA-256",
      "phase.done": "Готово",
      "phase.stopped": "Остановлено",
      "phase.error": "Ошибка",
      "phase.interrupted": "Прервано в прошлом сеансе (повторный запуск начнётся с нуля)",
      "progress.done": "Готово",
      "progress.pausedSession": "На паузе (продолжение только в этом сеансе)",
      "progress.interrupted": "Сохранена только запись; повтор начнётся с нуля",
      "help.body": "1. Нажмите «Новая задача / Скачать полный пакет» и укажите URL, папку, имя задачи, ZIP/папку, формат содержимого и режим вывода.\n2. Нажмите «Сканировать»: ограниченная фоновая выборка покажет ожидаемые страницы, размер, время и списки страниц/ресурсов-кандидатов.\n3. Снимите ненужных кандидатов и нажмите «Начать» для полного обхода. В прогрессе видны обход, ожидание ограничения скорости, очистка, экспорт, хеширование и текущий URL.\n4. Доступны пауза (продолжение только в этом сеансе), продолжить, остановить все и повторить. История сохраняется, но прерванная задача начинается заново.\n5. После завершения в «Подробнее» показаны созданные файлы, SHA-256 и сравнение с ожидаемым хешем.\n6. В дополнительных параметрах можно задать префикс пути, глубину, лимит страниц, интервал и ожидаемый SHA-256."
    }
  };
  Object.keys(EXTRA).forEach(function (code) {
    window.I18N[code] = Object.assign({}, window.I18N[code] || {}, EXTRA[code]);
  });
})();

/* Task-level scan workflow and post-completion hash verification strings. */
(function () {
  var MORE = {
    "zh-CN": {
      "button.addTask": "添加任务", "actions.scan": "扫描", "actions.startCrawl": "开始抓取", "actions.cancelScan": "取消扫描", "actions.rescan": "重新扫描", "actions.hashCheck": "哈希/校验哈希",
      "button.verify": "校验", "button.copyHash": "复制哈希",
      "settings.autoScan": "添加任务后自动扫描", "settings.autoScanHint": "只会自动扫描并停在“已扫描/待开始”，不会自动开始抓取。",
      "hint.addTask": "添加后任务进入列表，默认“待扫描”；需先扫描并确认候选，再点“开始抓取”。",
      "hash.title": "文件哈希与校验", "hash.overall": "整包 SHA-256", "hash.files": "生成文件（路径 / 大小 / SHA-256）", "hash.copyAll": "复制全部哈希", "hash.expectedPlaceholder": "输入预期 SHA-256（64 位十六进制，可选）", "hash.pass": "通过：SHA-256 一致", "hash.fail": "不一致：SHA-256 与预期不同", "hash.invalid": "请输入 64 位十六进制 SHA-256", "hash.notReady": "尚未计算", "hash.copy": "复制",
      "scan.title": "扫描 / 候选", "scan.pendingHint": "尚未扫描。点击“扫描”后台读取 robots、入口页与有限样本；不会全量下载资源。", "scan.noResult": "暂无扫描结果。",
      "progress.pendingScan": "等待扫描", "progress.scanned": "已扫描，待开始", "progress.queued": "队列中",
      "status.pendingScan": "待扫描", "status.scanning": "扫描中", "status.scanned": "已扫描 / 待开始", "status.crawling": "抓取中", "status.wait": "等待限速", "status.cleaning": "清洗中", "status.assets": "整理资源", "status.exporting": "导出中", "status.hashing": "哈希计算中",
      "toast.taskAdded": "任务已添加，状态：待扫描。请右键或点“扫描”。", "toast.scanStarted": "开始后台扫描…", "toast.scanCompleted": "扫描完成，状态：已扫描 / 待开始。确认候选后再点开始抓取。", "toast.scanCancelled": "已取消扫描。", "toast.selectionSaved": "候选选择已保存。", "toast.startFailed": "尚未满足开始条件：请先完成扫描。", "toast.hashPass": "校验通过：SHA-256 一致。", "toast.hashFail": "SHA-256 不一致，请查看详情与日志。", "toast.rehashStarted": "正在后台重新计算文件 SHA-256…",
      "help.body": "1. 点击底部“新建任务 / 下载完整包”，填写 URL、保存位置、任务名、ZIP/文件夹、内容格式和输出方式，点“添加任务”。弹窗只添加任务，不扫描也不开始。\n2. 新任务进入列表，状态为“待扫描”。右键任务或点行内“扫描”运行后台有限样本扫描；设置里可开启“添加任务后自动扫描”，但仍会停在“已扫描/待开始”。\n3. 扫描完成后双击任务/右键“哈希/校验哈希”之外可打开详情：查看预计页数、体积、耗时和候选页面/资源，取消勾选不需要的项即可保存。\n4. 确认后右键“开始抓取”/行内“开始抓取”才真正抓取、清洗、导出。进度会显示抓取中/等待限速/清洗中/导出中/哈希计算中。\n5. 完成后任务详情显示每个生成文件的 SHA-256 与整包 SHA-256，可复制单个或全部哈希；输入预期 SHA-256 再点“校验”做比对。\n6. 右键菜单：打开、打开所在目录、扫描、开始抓取、暂停/继续、停止、删除、查看日志、哈希/校验哈希。暂停仅当前会话可继续，中断任务重试会从头抓取。"
    },
    "zh-TW": {
      "button.addTask": "新增任務", "actions.scan": "掃描", "actions.startCrawl": "開始抓取", "actions.cancelScan": "取消掃描", "actions.rescan": "重新掃描", "actions.hashCheck": "雜湊/校驗雜湊",
      "button.verify": "校驗", "button.copyHash": "複製雜湊",
      "settings.autoScan": "新增任務後自動掃描", "settings.autoScanHint": "只會自動掃描並停在「已掃描/待開始」，不會自動開始抓取。",
      "hint.addTask": "新增後任務進入清單，預設「待掃描」；需先掃描並確認候選，再點「開始抓取」。",
      "hash.title": "檔案雜湊與校驗", "hash.overall": "整包 SHA-256", "hash.files": "產生檔案（路徑 / 大小 / SHA-256）", "hash.copyAll": "複製全部雜湊", "hash.expectedPlaceholder": "輸入預期 SHA-256（64 位十六進位，選填）", "hash.pass": "通過：SHA-256 一致", "hash.fail": "不一致：SHA-256 與預期不同", "hash.invalid": "請輸入 64 位十六進位 SHA-256", "hash.notReady": "尚未計算", "hash.copy": "複製",
      "scan.title": "掃描 / 候選", "scan.pendingHint": "尚未掃描。點「掃描」在背景讀取 robots、入口頁與有限樣本；不會全量下載資源。", "scan.noResult": "暫無掃描結果。",
      "progress.pendingScan": "等待掃描", "progress.scanned": "已掃描，待開始", "progress.queued": "佇列中",
      "status.pendingScan": "待掃描", "status.scanning": "掃描中", "status.scanned": "已掃描 / 待開始", "status.crawling": "抓取中", "status.wait": "等待限速", "status.cleaning": "清洗中", "status.assets": "整理資源", "status.exporting": "匯出中", "status.hashing": "雜湊計算中",
      "toast.taskAdded": "任務已新增，狀態：待掃描。請右鍵或點「掃描」。", "toast.scanStarted": "開始背景掃描…", "toast.scanCompleted": "掃描完成，狀態：已掃描 / 待開始。確認候選後再點開始抓取。", "toast.scanCancelled": "已取消掃描。", "toast.selectionSaved": "候選選擇已儲存。", "toast.startFailed": "尚未滿足開始條件：請先完成掃描。", "toast.hashPass": "校驗通過：SHA-256 一致。", "toast.hashFail": "SHA-256 不一致，請查看詳情與日誌。", "toast.rehashStarted": "正在背景重新計算檔案 SHA-256…"
    },
    "en-US": {
      "button.addTask": "Add task", "actions.scan": "Scan", "actions.startCrawl": "Start crawl", "actions.cancelScan": "Cancel scan", "actions.rescan": "Rescan", "actions.hashCheck": "Hash / verify hash",
      "button.verify": "Verify", "button.copyHash": "Copy hash",
      "settings.autoScan": "Auto-scan after adding a task", "settings.autoScanHint": "Only scans automatically and stops at Scanned / ready to start; it never starts crawling by itself.",
      "hint.addTask": "The task is added as Pending scan. Scan it and confirm candidates first, then click Start crawl.",
      "hash.title": "File hashes and verification", "hash.overall": "Archive SHA-256", "hash.files": "Generated files (path / size / SHA-256)", "hash.copyAll": "Copy all hashes", "hash.expectedPlaceholder": "Expected SHA-256 (64 hex characters, optional)", "hash.pass": "Passed: SHA-256 matches", "hash.fail": "Mismatch: SHA-256 differs from expected", "hash.invalid": "Enter a 64-character hexadecimal SHA-256", "hash.notReady": "Not calculated yet", "hash.copy": "Copy",
      "scan.title": "Scan / candidates", "scan.pendingHint": "Not scanned yet. Click Scan to read robots, the entry page and a bounded sample in the background; it does not download all resources.", "scan.noResult": "No scan result yet.",
      "progress.pendingScan": "Waiting for scan", "progress.scanned": "Scanned, ready to start", "progress.queued": "Queued",
      "status.pendingScan": "Pending scan", "status.scanning": "Scanning", "status.scanned": "Scanned / ready", "status.crawling": "Crawling", "status.wait": "Waiting for rate limit", "status.cleaning": "Cleaning", "status.assets": "Collecting assets", "status.exporting": "Exporting", "status.hashing": "Computing hashes",
      "toast.taskAdded": "Task added with status Pending scan. Right-click it or click Scan.", "toast.scanStarted": "Background scan started…", "toast.scanCompleted": "Scan complete: Scanned / ready. Review candidates before starting the crawl.", "toast.scanCancelled": "Scan cancelled.", "toast.selectionSaved": "Candidate selection saved.", "toast.startFailed": "Cannot start yet: finish the scan first.", "toast.hashPass": "Verification passed: SHA-256 matches.", "toast.hashFail": "SHA-256 mismatch. See details and log.", "toast.rehashStarted": "Recalculating file SHA-256 in the background…",
      "help.body": "1. Click New task / Download full pack, fill in URL, save location, task name, ZIP/folder, content format and output mode, then click Add task. The dialog only adds a task; it neither scans nor starts a crawl.\n2. The new task appears as Pending scan. Right-click it or use the row Scan button for a bounded background scan. Settings can enable Auto-scan after adding, but it still stops at Scanned / ready to start.\n3. Open task details to view estimated pages, size, time and candidate pages/resources; uncheck anything you do not want and the selection is saved.\n4. After confirming, use Start crawl from the context menu or row. Only then does the task crawl, clean and export. Progress shows Crawling / Waiting for rate limit / Cleaning / Exporting / Computing hashes.\n5. Completed details show every generated file's SHA-256 and the archive SHA-256, with copy-one/copy-all buttons. Enter an expected SHA-256 and click Verify to compare.\n6. Context menu: Open, Open containing folder, Scan, Start crawl, Pause/Resume, Stop, Delete, View log, Hash / verify hash. Pause is resumable only in this session; retrying an interrupted job crawls from scratch."
    },
    "ja-JP": {
      "button.addTask": "タスク追加", "actions.scan": "スキャン", "actions.startCrawl": "クロール開始", "actions.cancelScan": "スキャン取消", "actions.rescan": "再スキャン", "actions.hashCheck": "ハッシュ / ハッシュ検証",
      "button.verify": "検証", "button.copyHash": "ハッシュをコピー",
      "settings.autoScan": "タスク追加後に自動スキャン", "settings.autoScanHint": "自動スキャンのみ行い「スキャン済み / 開始待ち」で停止します。自動でクロールは開始しません。",
      "hint.addTask": "追加後は「スキャン待ち」になります。先にスキャンして候補を確認し、「クロール開始」を押してください。",
      "hash.title": "ファイルハッシュと検証", "hash.overall": "アーカイブ SHA-256", "hash.files": "生成ファイル（パス / サイズ / SHA-256）", "hash.copyAll": "全ハッシュをコピー", "hash.expectedPlaceholder": "期待する SHA-256（64 桁の 16 進数、任意）", "hash.pass": "合格：SHA-256 一致", "hash.fail": "不一致：SHA-256 が期待値と異なります", "hash.invalid": "64 桁の 16 進数 SHA-256 を入力してください", "hash.notReady": "未計算", "hash.copy": "コピー",
      "scan.title": "スキャン / 候補", "scan.pendingHint": "未スキャンです。「スキャン」でバックグラウンドに robots、入口ページ、限られたサンプルを読みます。全リソースはダウンロードしません。", "scan.noResult": "スキャン結果はありません。",
      "progress.pendingScan": "スキャン待ち", "progress.scanned": "スキャン済み・開始待ち", "progress.queued": "キュー待ち",
      "status.pendingScan": "スキャン待ち", "status.scanning": "スキャン中", "status.scanned": "スキャン済み / 開始待ち", "status.crawling": "クロール中", "status.wait": "レート制限待機", "status.cleaning": "本文を整理中", "status.assets": "リソース収集中", "status.exporting": "書き出し中", "status.hashing": "ハッシュ計算中",
      "toast.taskAdded": "タスクを追加しました（スキャン待ち）。右クリックか「スキャン」を押してください。", "toast.scanStarted": "バックグラウンドスキャンを開始しました…", "toast.scanCompleted": "スキャン完了：スキャン済み / 開始待ち。候補を確認してから開始してください。", "toast.scanCancelled": "スキャンをキャンセルしました。", "toast.selectionSaved": "候補の選択を保存しました。", "toast.startFailed": "まだ開始できません。先にスキャンを完了してください。", "toast.hashPass": "検証合格：SHA-256 が一致しました。", "toast.hashFail": "SHA-256 が一致しません。詳細とログを確認してください。", "toast.rehashStarted": "ファイルの SHA-256 をバックグラウンドで再計算中…"
    },
    "ko-KR": {
      "button.addTask": "작업 추가", "actions.scan": "스캔", "actions.startCrawl": "크롤링 시작", "actions.cancelScan": "스캔 취소", "actions.rescan": "다시 스캔", "actions.hashCheck": "해시 / 해시 검증",
      "button.verify": "검증", "button.copyHash": "해시 복사",
      "settings.autoScan": "작업 추가 후 자동 스캔", "settings.autoScanHint": "자동 스캔만 수행하고 '스캔 완료 / 시작 대기'에서 멈춥니다. 자동으로 크롤링을 시작하지 않습니다.",
      "hint.addTask": "추가 후 작업은 '스캔 대기' 상태가 됩니다. 먼저 스캔하고 후보를 확인한 뒤 '크롤링 시작'을 누르세요.",
      "hash.title": "파일 해시 및 검증", "hash.overall": "전체 패키지 SHA-256", "hash.files": "생성 파일(경로 / 크기 / SHA-256)", "hash.copyAll": "전체 해시 복사", "hash.expectedPlaceholder": "예상 SHA-256(16진수 64자, 선택)", "hash.pass": "통과: SHA-256 일치", "hash.fail": "불일치: SHA-256이 예상과 다릅니다", "hash.invalid": "16진수 64자 SHA-256을 입력하세요", "hash.notReady": "아직 계산되지 않음", "hash.copy": "복사",
      "scan.title": "스캔 / 후보", "scan.pendingHint": "아직 스캔하지 않았습니다. 스캔을 누르면 백그라운드에서 robots, 시작 페이지, 제한된 샘플을 읽습니다. 모든 리소스를 다운로드하지 않습니다.", "scan.noResult": "스캔 결과가 없습니다.",
      "progress.pendingScan": "스캔 대기", "progress.scanned": "스캔 완료, 시작 대기", "progress.queued": "대기열",
      "status.pendingScan": "스캔 대기", "status.scanning": "스캔 중", "status.scanned": "스캔 완료 / 시작 대기", "status.crawling": "크롤링 중", "status.wait": "속도 제한 대기", "status.cleaning": "정리 중", "status.assets": "리소스 수집 중", "status.exporting": "내보내는 중", "status.hashing": "해시 계산 중",
      "toast.taskAdded": "작업이 추가되었습니다(스캔 대기). 마우스 오른쪽 메뉴 또는 스캔을 누르세요.", "toast.scanStarted": "백그라운드 스캔을 시작했습니다…", "toast.scanCompleted": "스캔 완료: 스캔 완료 / 시작 대기. 후보를 확인한 뒤 시작하세요.", "toast.scanCancelled": "스캔을 취소했습니다.", "toast.selectionSaved": "후보 선택이 저장되었습니다.", "toast.startFailed": "아직 시작할 수 없습니다. 먼저 스캔을 완료하세요.", "toast.hashPass": "검증 통과: SHA-256이 일치합니다.", "toast.hashFail": "SHA-256이 일치하지 않습니다. 세부정보와 로그를 확인하세요.", "toast.rehashStarted": "백그라운드에서 파일 SHA-256을 다시 계산 중…"
    },
    "fr-FR": {
      "button.addTask": "Ajouter la tâche", "actions.scan": "Analyser", "actions.startCrawl": "Démarrer l’exploration", "actions.cancelScan": "Annuler l’analyse", "actions.rescan": "Réanalyser", "actions.hashCheck": "Hash / vérifier le hash",
      "button.verify": "Vérifier", "button.copyHash": "Copier le hash",
      "settings.autoScan": "Analyser automatiquement après ajout", "settings.autoScanHint": "Analyse seulement et s’arrête à « Analysé / prêt à démarrer » ; ne démarre jamais l’exploration automatiquement.",
      "hint.addTask": "La tâche est ajoutée avec le statut À analyser. Analysez-la et confirmez les candidats, puis cliquez sur Démarrer l’exploration.",
      "hash.title": "Hashes des fichiers et vérification", "hash.overall": "SHA-256 de l’archive", "hash.files": "Fichiers générés (chemin / taille / SHA-256)", "hash.copyAll": "Copier tous les hashes", "hash.expectedPlaceholder": "SHA-256 attendu (64 caractères hex, facultatif)", "hash.pass": "Réussi : le SHA-256 correspond", "hash.fail": "Échec : le SHA-256 diffère de l’attendu", "hash.invalid": "Saisissez un SHA-256 hexadécimal de 64 caractères", "hash.notReady": "Pas encore calculé", "hash.copy": "Copier",
      "scan.title": "Analyse / candidats", "scan.pendingHint": "Pas encore analysé. Cliquez sur Analyser pour lire en arrière-plan robots, la page d’entrée et un échantillon limité ; aucun téléchargement complet.", "scan.noResult": "Aucun résultat d’analyse.",
      "progress.pendingScan": "En attente d’analyse", "progress.scanned": "Analysé, prêt à démarrer", "progress.queued": "En file",
      "status.pendingScan": "À analyser", "status.scanning": "Analyse en cours", "status.scanned": "Analysé / prêt", "status.crawling": "Exploration", "status.wait": "Attente limite de débit", "status.cleaning": "Nettoyage", "status.assets": "Collecte des ressources", "status.exporting": "Export", "status.hashing": "Calcul des hashes",
      "toast.taskAdded": "Tâche ajoutée : À analyser. Clic droit ou cliquez sur Analyser.", "toast.scanStarted": "Analyse en arrière-plan démarrée…", "toast.scanCompleted": "Analyse terminée : Analysé / prêt. Vérifiez les candidats avant de démarrer.", "toast.scanCancelled": "Analyse annulée.", "toast.selectionSaved": "Sélection des candidats enregistrée.", "toast.startFailed": "Impossible de démarrer : terminez d’abord l’analyse.", "toast.hashPass": "Vérification réussie : SHA-256 identique.", "toast.hashFail": "SHA-256 différent. Voir les détails et le journal.", "toast.rehashStarted": "Recalcul des SHA-256 en arrière-plan…"
    },
    "de-DE": {
      "button.addTask": "Aufgabe hinzufügen", "actions.scan": "Vorscan", "actions.startCrawl": "Crawl starten", "actions.cancelScan": "Scan abbrechen", "actions.rescan": "Neu scannen", "actions.hashCheck": "Hash / Hash prüfen",
      "button.verify": "Prüfen", "button.copyHash": "Hash kopieren",
      "settings.autoScan": "Nach dem Hinzufügen automatisch scannen", "settings.autoScanHint": "Scannt nur automatisch und bleibt bei „Gescannt / bereit“ stehen; startet nie automatisch einen Crawl.",
      "hint.addTask": "Die Aufgabe wird als „Scan ausstehend“ hinzugefügt. Erst scannen und Kandidaten bestätigen, dann „Crawl starten“.",
      "hash.title": "Datei-Hashes und Prüfung", "hash.overall": "Archiv-SHA-256", "hash.files": "Erzeugte Dateien (Pfad / Größe / SHA-256)", "hash.copyAll": "Alle Hashes kopieren", "hash.expectedPlaceholder": "Erwarteter SHA-256 (64 Hex-Zeichen, optional)", "hash.pass": "Bestanden: SHA-256 stimmt überein", "hash.fail": "Abweichung: SHA-256 weicht vom Erwartungswert ab", "hash.invalid": "Bitte 64-stelliges hexadezimales SHA-256 eingeben", "hash.notReady": "Noch nicht berechnet", "hash.copy": "Kopieren",
      "scan.title": "Scan / Kandidaten", "scan.pendingHint": "Noch nicht gescannt. „Vorscan“ liest im Hintergrund robots, Einstiegsseite und eine begrenzte Stichprobe; es werden nicht alle Ressourcen geladen.", "scan.noResult": "Noch kein Scan-Ergebnis.",
      "progress.pendingScan": "Wartet auf Scan", "progress.scanned": "Gescannt, bereit zum Start", "progress.queued": "In Warteschlange",
      "status.pendingScan": "Scan ausstehend", "status.scanning": "Wird gescannt", "status.scanned": "Gescannt / bereit", "status.crawling": "Wird gecrawlt", "status.wait": "Warten auf Ratenbegrenzung", "status.cleaning": "Wird bereinigt", "status.assets": "Ressourcen sammeln", "status.exporting": "Export läuft", "status.hashing": "Hashes berechnen",
      "toast.taskAdded": "Aufgabe als „Scan ausstehend“ hinzugefügt. Rechtsklick oder „Vorscan“.", "toast.scanStarted": "Hintergrund-Scan gestartet…", "toast.scanCompleted": "Scan fertig: Gescannt / bereit. Kandidaten prüfen, dann starten.", "toast.scanCancelled": "Scan abgebrochen.", "toast.selectionSaved": "Kandidatenauswahl gespeichert.", "toast.startFailed": "Start noch nicht möglich: bitte zuerst scannen.", "toast.hashPass": "Prüfung bestanden: SHA-256 stimmt überein.", "toast.hashFail": "SHA-256 weicht ab. Details und Protokoll prüfen.", "toast.rehashStarted": "Datei-SHA-256 werden im Hintergrund neu berechnet…"
    },
    "es-ES": {
      "button.addTask": "Añadir tarea", "actions.scan": "Escanear", "actions.startCrawl": "Iniciar rastreo", "actions.cancelScan": "Cancelar escaneo", "actions.rescan": "Volver a escanear", "actions.hashCheck": "Hash / verificar hash",
      "button.verify": "Verificar", "button.copyHash": "Copiar hash",
      "settings.autoScan": "Escanear automáticamente tras añadir", "settings.autoScanHint": "Solo escanea y se detiene en «Escaneado / listo para iniciar»; nunca inicia el rastreo automáticamente.",
      "hint.addTask": "La tarea se añade como Pendiente de escaneo. Primero escanea y confirma candidatos; después pulsa Iniciar rastreo.",
      "hash.title": "Hashes de archivos y verificación", "hash.overall": "SHA-256 del paquete", "hash.files": "Archivos generados (ruta / tamaño / SHA-256)", "hash.copyAll": "Copiar todos los hashes", "hash.expectedPlaceholder": "SHA-256 esperado (64 hex, opcional)", "hash.pass": "Correcto: el SHA-256 coincide", "hash.fail": "No coincide: el SHA-256 difiere del esperado", "hash.invalid": "Introduce un SHA-256 hexadecimal de 64 caracteres", "hash.notReady": "Aún no calculado", "hash.copy": "Copiar",
      "scan.title": "Escaneo / candidatos", "scan.pendingHint": "Aún no escaneado. Pulsa Escanear para leer en segundo plano robots, la página de entrada y una muestra limitada; no descarga todos los recursos.", "scan.noResult": "Aún no hay resultado de escaneo.",
      "progress.pendingScan": "Pendiente de escaneo", "progress.scanned": "Escaneado, listo para iniciar", "progress.queued": "En cola",
      "status.pendingScan": "Pendiente de escaneo", "status.scanning": "Escaneando", "status.scanned": "Escaneado / listo", "status.crawling": "Rastreando", "status.wait": "Esperando límite de velocidad", "status.cleaning": "Limpiando", "status.assets": "Recopilando recursos", "status.exporting": "Exportando", "status.hashing": "Calculando hashes",
      "toast.taskAdded": "Tarea añadida: Pendiente de escaneo. Usa el clic derecho o Escanear.", "toast.scanStarted": "Escaneo en segundo plano iniciado…", "toast.scanCompleted": "Escaneo terminado: Escaneado / listo. Revisa candidatos antes de iniciar.", "toast.scanCancelled": "Escaneo cancelado.", "toast.selectionSaved": "Selección de candidatos guardada.", "toast.startFailed": "Aún no se puede iniciar: termina primero el escaneo.", "toast.hashPass": "Verificación correcta: SHA-256 coincide.", "toast.hashFail": "El SHA-256 no coincide. Revisa detalles y registro.", "toast.rehashStarted": "Recalculando SHA-256 de archivos en segundo plano…"
    },
    "ru-RU": {
      "button.addTask": "Добавить задачу", "actions.scan": "Сканировать", "actions.startCrawl": "Начать обход", "actions.cancelScan": "Отменить сканирование", "actions.rescan": "Сканировать заново", "actions.hashCheck": "Хеш / проверить хеш",
      "button.verify": "Проверить", "button.copyHash": "Копировать хеш",
      "settings.autoScan": "Автосканирование после добавления задачи", "settings.autoScanHint": "Выполняет только сканирование и останавливается на «Отсканировано / готово к запуску»; никогда не начинает обход автоматически.",
      "hint.addTask": "Задача добавляется со статусом «Ожидает сканирования». Сначала отсканируйте и подтвердите кандидатов, затем нажмите «Начать обход».",
      "hash.title": "Хеши файлов и проверка", "hash.overall": "SHA-256 архива", "hash.files": "Созданные файлы (путь / размер / SHA-256)", "hash.copyAll": "Копировать все хеши", "hash.expectedPlaceholder": "Ожидаемый SHA-256 (64 hex-символа, необязательно)", "hash.pass": "Проверка пройдена: SHA-256 совпадает", "hash.fail": "Не совпадает: SHA-256 отличается от ожидаемого", "hash.invalid": "Введите 64 шестнадцатеричных символа SHA-256", "hash.notReady": "Ещё не вычислено", "hash.copy": "Копировать",
      "scan.title": "Сканирование / кандидаты", "scan.pendingHint": "Сканирование ещё не выполнялось. Нажмите «Сканировать», чтобы в фоне прочитать robots, начальную страницу и ограниченную выборку; полная загрузка ресурсов не выполняется.", "scan.noResult": "Результатов сканирования пока нет.",
      "progress.pendingScan": "Ожидает сканирования", "progress.scanned": "Отсканировано, готово к запуску", "progress.queued": "В очереди",
      "status.pendingScan": "Ожидает сканирования", "status.scanning": "Сканирование", "status.scanned": "Отсканировано / готово", "status.crawling": "Обход страниц", "status.wait": "Ожидание ограничения скорости", "status.cleaning": "Очистка", "status.assets": "Сбор ресурсов", "status.exporting": "Экспорт", "status.hashing": "Вычисление хешей",
      "toast.taskAdded": "Задача добавлена: Ожидает сканирования. Используйте контекстное меню или «Сканировать».", "toast.scanStarted": "Фоновое сканирование запущено…", "toast.scanCompleted": "Сканирование завершено: Отсканировано / готово. Проверьте кандидатов перед запуском.", "toast.scanCancelled": "Сканирование отменено.", "toast.selectionSaved": "Выбор кандидатов сохранён.", "toast.startFailed": "Пока нельзя начать: сначала завершите сканирование.", "toast.hashPass": "Проверка пройдена: SHA-256 совпадает.", "toast.hashFail": "SHA-256 не совпадает. Смотрите подробности и журнал.", "toast.rehashStarted": "Идёт фоновый пересчёт SHA-256 файлов…"
    }
  };
  Object.keys(MORE).forEach(function (code) {
    window.I18N[code] = Object.assign({}, window.I18N[code] || {}, MORE[code]);
  });
})();

/* Keep the help text in step with the task-level scan flow. */
(function () {
  var HELP3 = {
    "zh-TW": "1. 底部「新建任務 / 下載完整包」只填 URL、儲存位置、任務名、ZIP/資料夾、內容格式與輸出方式，點「新增任務」；彈窗不掃描也不開始。\n2. 新任務在清單中為「待掃描」。右鍵或列內按「掃描」在背景做有限樣本掃描；設定可開啟「新增後自動掃描」，但仍會停在「已掃描/待開始」。\n3. 開啟詳情可看預計頁數/大小/時間與候選頁面/資源，取消勾選即儲存。\n4. 確認後按右鍵或列內「開始抓取」才真正抓取、清洗、匯出。\n5. 完成後詳情列出每個產生檔案與整包的 SHA-256，可複製單一或全部；輸入預期 SHA-256 再按「校驗」。\n6. 右鍵：開啟、開啟所在目錄、掃描、開始抓取、暫停/繼續、停止、刪除、查看日誌、雜湊/校驗雜湊。暫停僅本次工作階段可續，重試中斷任務會從頭抓取。",
    "ja-JP": "1. 「新しいタスク / 完全パッケージをダウンロード」では URL、保存先、タスク名、ZIP/フォルダ、内容形式、出力方式だけを入力し「タスク追加」を押します。ダイアログ内ではスキャンも開始も行いません。\n2. 新しいタスクは「スキャン待ち」で一覧に入ります。右クリックか行の「スキャン」でバックグラウンドの限られたサンプルをスキャンします。設定の自動スキャンも「スキャン済み / 開始待ち」で停止します。\n3. 詳細を開くと推定ページ数・サイズ・時間と候補ページ/リソースが表示され、不要な項目のチェックを外すと保存されます。\n4. 確認後、右クリックか行の「クロール開始」で初めてクロール・整理・書き出しを行います。\n5. 完了後の詳細には各生成ファイルとアーカイブ全体の SHA-256 が表示され、個別/全部のコピーと期待値の検証ができます。\n6. 右クリック: 開く、フォルダーを開く、スキャン、クロール開始、一時停止/再開、停止、削除、ログ、ハッシュ / ハッシュ検証。一時停止はこのセッション内のみ再開可能で、中断タスクの再試行は最初からです。",
    "ko-KR": "1. 새 작업 / 전체 패키지 다운로드에서는 URL, 저장 위치, 작업 이름, ZIP/폴더, 콘텐츠 형식, 출력 방식만 입력하고 작업 추가를 누릅니다. 대화상자에서는 스캔이나 시작을 하지 않습니다.\n2. 새 작업은 스캔 대기 상태로 목록에 들어갑니다. 마우스 오른쪽 메뉴나 행의 스캔으로 백그라운드 제한 샘플 스캔을 실행합니다. 설정의 자동 스캔도 스캔 완료 / 시작 대기에서 멈춥니다.\n3. 세부정보에서 예상 페이지 수·크기·시간과 후보 페이지/리소스를 보고 원하지 않는 항목을 체크 해제하면 저장됩니다.\n4. 확인 후 마우스 오른쪽 메뉴나 행의 크롤링 시작을 눌러야 실제 크롤링·정리·내보내기가 실행됩니다.\n5. 완료 후 세부정보에 각 생성 파일과 전체 패키지의 SHA-256이 표시되며 개별/전체 복사와 예상 해시 검증을 지원합니다.\n6. 마우스 오른쪽 메뉴: 열기, 폴더 열기, 스캔, 크롤링 시작, 일시정지/계속, 중지, 삭제, 로그 보기, 해시 / 해시 검증. 일시정지는 이 세션에서만 계속 가능하며 중단된 작업 재시도는 처음부터 시작합니다.",
    "fr-FR": "1. Nouvelle tâche / Télécharger le paquet complet sert uniquement à saisir URL, dossier, nom, ZIP/dossier, format et mode de sortie, puis Ajouter la tâche. La boîte ne scanne ni ne démarre rien.\n2. La tâche apparaît comme À analyser. Le clic droit ou le bouton Analyser lance une analyse limitée en arrière-plan ; l’option d’analyse automatique s’arrête elle aussi à Analysé / prêt à démarrer.\n3. Les détails affichent pages, taille et durée estimées ainsi que les pages/ressources candidates ; décochez ce que vous ne voulez pas, la sélection est enregistrée.\n4. Après confirmation, Démarrer l’exploration (clic droit ou ligne) lance réellement le crawl, le nettoyage et l’export.\n5. Une fois terminé, les détails montrent le SHA-256 de chaque fichier et de l’archive, avec copie individuelle/totale et vérification face à un SHA-256 attendu.\n6. Menu contextuel : Ouvrir, Ouvrir le dossier, Analyser, Démarrer l’exploration, Pause/Reprendre, Arrêter, Supprimer, Voir le journal, Hash / vérifier le hash. La pause n’est reprise que dans cette session ; réessayer une tâche interrompue repart de zéro.",
    "de-DE": "1. „Neue Aufgabe / Gesamtpaket herunterladen“ dient nur der Eingabe von URL, Speicherort, Aufgabenname, ZIP/Ordner, Format und Ausgabemodus; dann „Aufgabe hinzufügen“ klicken. Der Dialog scannt nicht und startet nicht.\n2. Die Aufgabe erscheint als „Scan ausstehend“. Rechtsklick oder Zeilen-Schaltfläche „Vorscan“ startet den begrenzten Hintergrund-Scan; auch die automatische Option endet bei „Gescannt / bereit“.\n3. In den Details stehen geschätzte Seiten, Größe, Dauer sowie Kandidatenseiten/-ressourcen; unerwünschte Kandidaten abwählen wird sofort gespeichert.\n4. Nach Bestätigung starten erst „Crawl starten“ per Rechtsklick oder Zeile den eigentlichen Crawl, die Bereinigung und den Export.\n5. Nach Abschluss zeigen die Details SHA-256 je Datei und für das Archiv, mit Kopieren einzeln/alle und Prüfung gegen einen erwarteten SHA-256.\n6. Kontextmenü: Öffnen, Ordner öffnen, Vorscan, Crawl starten, Pause/Fortsetzen, Stoppen, Löschen, Protokoll ansehen, Hash / Hash prüfen. Pause gilt nur in dieser Sitzung; unterbrochene Aufgaben beginnen beim erneuten Versuch von vorn.",
    "es-ES": "1. Nueva tarea / Descargar paquete completo solo sirve para indicar URL, carpeta, nombre, ZIP/carpeta, formato y modo de salida, y pulsar Añadir tarea. El diálogo no escanea ni inicia nada.\n2. La tarea aparece como Pendiente de escaneo. El clic derecho o el botón Escanear lanzan un escaneo limitado en segundo plano; la opción automática también se detiene en Escaneado / listo.\n3. Los detalles muestran páginas, tamaño y tiempo estimados, además de páginas/recursos candidatos; desmarca lo que no quieras y se guarda.\n4. Tras confirmar, Iniciar rastreo (clic derecho o fila) es lo que realmente rastrea, limpia y exporta.\n5. Al terminar, los detalles muestran el SHA-256 de cada archivo y del paquete, con copia individual/total y verificación frente a un SHA-256 esperado.\n6. Menú contextual: Abrir, Abrir carpeta, Escanear, Iniciar rastreo, Pausar/Reanudar, Detener, Eliminar, Ver registro, Hash / verificar hash. La pausa solo se reanuda en esta sesión; reintentar una tarea interrumpida empieza desde cero.",
    "ru-RU": "1. «Новая задача / Скачать полный пакет» служит только для ввода URL, папки, имени, ZIP/папки, формата и режима вывода; затем «Добавить задачу». Диалог не сканирует и не запускает обход.\n2. Задача появляется как «Ожидает сканирования». Контекстное меню или кнопка «Сканировать» запускают фоновое сканирование ограниченной выборки; автоматическая опция тоже останавливается на «Отсканировано / готово».\n3. В подробностях видны оценка страниц, размера, времени и списки страниц/ресурсов-кандидатов; снимите ненужные галочки — выбор сохранится.\n4. После подтверждения только «Начать обход» (меню или строка) запускает обход, очистку и экспорт.\n5. После завершения подробности показывают SHA-256 каждого файла и всего архива, копирование по одному/всех и проверку против ожидаемого SHA-256.\n6. Контекстное меню: Открыть, Открыть папку, Сканировать, Начать обход, Пауза/Продолжить, Остановить, Удалить, Журнал, Хеш / проверить хеш. Пауза возобновляется только в этом сеансе; повтор прерванной задачи начинается с нуля."
  };
  Object.keys(HELP3).forEach(function (code) {
    window.I18N[code] = Object.assign({}, window.I18N[code] || {}, { "help.body": HELP3[code] });
  });
})();

/* Corrected pre-scan-then-create-task flow strings. */
(function () {
  var FINAL = {
    "zh-CN": {
      "hint.scanEntry": "粘贴公开 HTTP/HTTPS 页面地址，点“扫描/预扫描”先在后台做有限样本探测；扫描阶段不创建任务、不写入历史、不抓取。",
      "button.createAndStart": "创建任务并开始", "button.createOnly": "仅创建任务", "scan.startUrl": "起始 URL：", "toast.taskQueued": "任务已创建并加入队列，等待开始。",
      "hint.confirmFlow": "确认候选与保存选项后，选择“创建任务并开始”或“仅创建任务”；取消或关闭不会创建任务，也不会产生 output。",
      "help.body": "1. 点底部“新建任务”，小窗口只输入公开 URL 并点“扫描/预扫描”。扫描在后台读取 robots、入口页、同源链接与有限样本（最多 3 页），不创建任务、不写历史、不抓取、不下载全量资源；可随时取消。\n2. 扫描完成后在同一窗口展示起始 URL、预计页数/体积/耗时和候选页面/资源，可取消勾选部分项；填写保存位置（默认系统下载目录）、容器 ZIP/文件夹、内容格式 HTML/TXT/MD/JSON、输出方式与折叠的高级参数。\n3. 点“创建任务并开始”才创建正式任务并开始抓取；点“仅创建任务”只加入队列，之后可用开始按钮启动；点“取消”或关闭窗口不创建任何任务、不留记录/输出。\n4. 任务列表只显示已确认创建的任务，状态为抓取中/等待限速/清洗中/导出中/哈希计算中/已完成/失败/暂停/队列。\n5. 完成后右键“哈希/校验哈希”或打开详情查看每个生成文件及整包 SHA-256，可复制单个/全部；输入预期 SHA-256 点“校验”，一致通过，不一致提示并写日志。\n6. 右键菜单：打开、打开所在目录、暂停/继续、停止、删除、查看日志、哈希/校验哈希。暂停仅当前会话可继续，中断任务重试会从头抓取。"
    },
    "zh-TW": {
      "hint.scanEntry": "貼上公開 HTTP/HTTPS 頁面網址，點「掃描/預掃描」先在背景做有限樣本探測；掃描階段不建立任務、不寫入歷史、不抓取。",
      "button.createAndStart": "建立任務並開始", "button.createOnly": "僅建立任務", "scan.startUrl": "起始 URL：", "toast.taskQueued": "任務已建立並加入佇列，等待開始。",
      "hint.confirmFlow": "確認候選與儲存選項後，選擇「建立任務並開始」或「僅建立任務」；取消或關閉不會建立任務，也不會產生 output。",
      "help.body": "1. 點底部「新建任務」，小視窗只輸入公開 URL 並點「掃描/預掃描」。掃描在背景讀取 robots、入口頁、同源連結與有限樣本（最多 3 頁），不建立任務、不寫歷史、不抓取、不下載全量資源；可隨時取消。\n2. 掃描完成後同一視窗顯示起始 URL、預計頁數/體積/耗時與候選頁面/資源，可取消勾選部分項；填寫儲存位置、容器 ZIP/資料夾、內容格式、輸出方式與折疊的高級參數。\n3. 點「建立任務並開始」才建立正式任務並開始抓取；點「僅建立任務」只加入佇列；取消或關閉不建立任何任務、不留記錄/輸出。\n4. 完成後右鍵「雜湊/校驗雜湊」查看每個產生檔案與整包 SHA-256，可複製並輸入預期值校驗。\n5. 右鍵：開啟、開啟所在目錄、暫停/繼續、停止、刪除、查看日誌、雜湊/校驗雜湊。暫停僅本次工作階段可續。"
    },
    "en-US": {
      "hint.scanEntry": "Paste a public HTTP/HTTPS page URL and click Scan / Pre-scan for a bounded background sample. Scanning creates no task, writes no history and does not crawl.",
      "button.createAndStart": "Create task and start", "button.createOnly": "Create task only", "scan.startUrl": "Start URL:", "toast.taskQueued": "Task created and queued, waiting to start.",
      "hint.confirmFlow": "Review candidates and saving options, then choose Create task and start or Create task only. Cancel or closing creates no task and no output.",
      "help.body": "1. Click New task, enter a public URL in the small dialog and click Scan / Pre-scan. The background scan reads robots, the entry page, same-origin links and a bounded sample (up to 3 pages); it does not create a task, write history, crawl or download all resources. It can be cancelled.\n2. The same dialog then shows the start URL, estimated pages/size/time and candidate pages/resources; uncheck anything you do not want. Set save location (default system Downloads folder), container ZIP/folder, content format HTML/TXT/MD/JSON, output mode and collapsed advanced options.\n3. Only Create task and start creates the official task and starts crawling. Create task only queues it without starting. Cancel or closing creates no task, no record and no output.\n4. The task list shows only confirmed tasks, with states crawling / waiting for rate limit / cleaning / exporting / computing hashes / completed / failed / paused / queued.\n5. Completed tasks: right-click Hash / verify hash or open Details to see every generated file and archive SHA-256; copy one/all or enter an expected SHA-256 and click Verify.\n6. Context menu: Open, Open containing folder, Pause/Resume, Stop, Delete, View log, Hash / verify hash. Pause is in-session only; interrupted tasks restart from scratch."
    },
    "ja-JP": {
      "hint.scanEntry": "公開 HTTP/HTTPS ページの URL を貼り付けて「スキャン / 事前スキャン」を押すと、バックグラウンドで限られたサンプルを調べます。スキャンではタスク作成・履歴保存・クロールは行いません。",
      "button.createAndStart": "タスクを作成して開始", "button.createOnly": "タスクのみ作成", "scan.startUrl": "開始 URL：", "toast.taskQueued": "タスクを作成してキューに追加しました。開始待ちです。",
      "hint.confirmFlow": "候補と保存設定を確認し、「タスクを作成して開始」または「タスクのみ作成」を選びます。キャンセルや閉じる操作ではタスクも出力も作りません。",
      "help.body": "1. 「新しいタスク」を押し、小さな画面で公開 URL を入力して「スキャン / 事前スキャン」を押します。バックグラウンドで robots、入口ページ、同一オリジンのリンクと限られたサンプル（最大 3 ページ）を読みます。タスク作成・履歴保存・クロール・全リソースのダウンロードは行わず、キャンセルできます。\n2. 完了後は同じ画面に開始 URL、推定ページ数・サイズ・時間、候補ページ/リソースが表示されます。不要な項目のチェックを外し、保存先、ZIP/フォルダ、内容形式、出力方式、折りたたまれた詳細設定を確認します。\n3. 「タスクを作成して開始」でのみ正式なタスクを作成してクロールを開始します。「タスクのみ作成」はキューに追加するだけです。キャンセル/閉じるではタスクも記録も出力も残りません。\n4. 完了後は右クリックの「ハッシュ / ハッシュ検証」または詳細で、各ファイルとアーカイブの SHA-256 を確認し、コピーや期待値の検証ができます。\n5. 右クリック: 開く、フォルダーを開く、一時停止/再開、停止、削除、ログ、ハッシュ / ハッシュ検証。一時停止はこのセッション内のみ有効です。"
    },
    "ko-KR": {
      "hint.scanEntry": "공개 HTTP/HTTPS 페이지 URL을 붙여 넣고 스캔/사전 스캔을 누르면 백그라운드에서 제한된 샘플을 조사합니다. 스캔 단계에서는 작업을 만들거나 기록을 쓰거나 크롤링하지 않습니다.",
      "button.createAndStart": "작업 생성 후 시작", "button.createOnly": "작업만 생성", "scan.startUrl": "시작 URL:", "toast.taskQueued": "작업을 생성해 대기열에 추가했습니다. 시작을 기다립니다.",
      "hint.confirmFlow": "후보와 저장 옵션을 확인한 뒤 작업 생성 후 시작 또는 작업만 생성을 선택하세요. 취소하거나 닫으면 작업과 출력이 만들어지지 않습니다.",
      "help.body": "1. 새 작업을 눌러 작은 창에 공개 URL을 입력하고 스캔/사전 스캔을 누릅니다. 백그라운드에서 robots, 시작 페이지, 동일 출처 링크와 제한된 샘플(최대 3페이지)을 읽으며 작업 생성·기록 저장·크롤링·전체 리소스 다운로드는 하지 않습니다. 취소할 수 있습니다.\n2. 스캔 후 같은 창에 시작 URL, 예상 페이지 수·크기·시간, 후보 페이지/리소스가 표시됩니다. 원하지 않는 항목의 체크를 해제하고 저장 위치, ZIP/폴더, 콘텐츠 형식, 출력 방식, 접힌 고급 설정을 확인합니다.\n3. 작업 생성 후 시작을 눌러야 정식 작업이 만들어지고 크롤링이 시작됩니다. 작업만 생성은 대기열에만 추가합니다. 취소/닫기는 작업, 기록, 출력을 만들지 않습니다.\n4. 완료 후 오른쪽 메뉴의 해시/해시 검증 또는 세부정보에서 각 파일과 전체 패키지의 SHA-256을 보고 복사하거나 예상 값을 검증합니다.\n5. 오른쪽 메뉴: 열기, 폴더 열기, 일시정지/계속, 중지, 삭제, 로그 보기, 해시/해시 검증. 일시정지는 이 세션에서만 계속 가능합니다."
    },
    "fr-FR": {
      "hint.scanEntry": "Collez une URL de page publique HTTP/HTTPS puis cliquez sur Analyser / Pré-analyser pour un échantillon limité en arrière-plan. L’analyse ne crée aucune tâche, n’écrit aucun historique et n’explore rien.",
      "button.createAndStart": "Créer la tâche et démarrer", "button.createOnly": "Créer la tâche seulement", "scan.startUrl": "URL de départ :", "toast.taskQueued": "Tâche créée et mise en file, en attente de démarrage.",
      "hint.confirmFlow": "Vérifiez les candidats et les options, puis choisissez Créer la tâche et démarrer ou Créer la tâche seulement. Annuler ou fermer ne crée ni tâche ni sortie.",
      "help.body": "1. Cliquez sur Nouvelle tâche, saisissez une URL publique dans la petite fenêtre puis sur Analyser / Pré-analyser. L’analyse en arrière-plan lit robots, la page d’entrée, les liens de même origine et un échantillon limité (3 pages max) ; elle ne crée pas de tâche, n’écrit pas d’historique, n’explore pas et ne télécharge pas toutes les ressources. Elle peut être annulée.\n2. La même fenêtre affiche ensuite l’URL de départ, les estimations pages/taille/durée et les pages/ressources candidates ; décochez ce que vous ne voulez pas. Réglez l’emplacement (par défaut le dossier Téléchargements du système), ZIP/dossier, format HTML/TXT/MD/JSON, mode de sortie et options avancées repliées.\n3. Seul Créer la tâche et démarrer crée la tâche officielle et lance l’exploration. Créer la tâche seulement la met en file. Annuler ou fermer ne crée ni tâche, ni enregistrement, ni sortie.\n4. Une fois terminé, Hash / vérifier le hash (clic droit) ou Détails affiche le SHA-256 de chaque fichier et de l’archive, avec copie et vérification face à une valeur attendue.\n5. Menu contextuel : Ouvrir, Ouvrir le dossier, Pause/Reprendre, Arrêter, Supprimer, Voir le journal, Hash / vérifier le hash. La pause ne dure que cette session."
    },
    "de-DE": {
      "hint.scanEntry": "Öffentliche HTTP/HTTPS-Seitenadresse einfügen und „Vorscan / Scannen“ klicken: eine begrenzte Stichprobe läuft im Hintergrund. Dabei werden keine Aufgabe, kein Verlauf und kein Crawl erzeugt.",
      "button.createAndStart": "Aufgabe erstellen und starten", "button.createOnly": "Nur Aufgabe erstellen", "scan.startUrl": "Start-URL:", "toast.taskQueued": "Aufgabe erstellt und in die Warteschlange eingereiht.",
      "hint.confirmFlow": "Kandidaten und Speicheroptionen prüfen, dann „Aufgabe erstellen und starten“ oder „Nur Aufgabe erstellen“ wählen. Abbrechen/Schließen erzeugt weder Aufgabe noch Ausgabe.",
      "help.body": "1. „Neue Aufgabe“ klicken, im kleinen Fenster eine öffentliche URL eingeben und „Vorscan / Scannen“ klicken. Der Hintergrund-Scan liest robots, Einstiegsseite, Links gleicher Herkunft und eine begrenzte Stichprobe (max. 3 Seiten); er erstellt keine Aufgabe, schreibt keinen Verlauf, crawlt nicht und lädt nicht alle Ressourcen. Abbrechen ist möglich.\n2. Danach zeigt dasselbe Fenster Start-URL, geschätzte Seiten/Größe/Dauer sowie Kandidatenseiten/-ressourcen; nicht gewünschte abwählen. Speicherort, ZIP/Ordner, Inhaltsformat, Ausgabemodus und eingeklappte erweiterte Optionen einstellen.\n3. Erst „Aufgabe erstellen und starten“ legt die Aufgabe an und startet den Crawl. „Nur Aufgabe erstellen“ reiht nur ein. Abbrechen/Schließen erzeugt keine Aufgabe, keinen Eintrag und keine Ausgabe.\n4. Nach Abschluss zeigt „Hash / Hash prüfen“ (Rechtsklick) oder Details die SHA-256 je Datei und für das Archiv; Kopieren und Vergleich mit Erwartungswert sind möglich.\n5. Kontextmenü: Öffnen, Ordner öffnen, Pause/Fortsetzen, Stoppen, Löschen, Protokoll ansehen, Hash / Hash prüfen. Pause gilt nur in dieser Sitzung."
    },
    "es-ES": {
      "hint.scanEntry": "Pega una URL pública HTTP/HTTPS y pulsa Escanear / Preexaminar para una muestra limitada en segundo plano. El escaneo no crea tareas, no escribe historial y no rastrea.",
      "button.createAndStart": "Crear tarea e iniciar", "button.createOnly": "Solo crear tarea", "scan.startUrl": "URL inicial:", "toast.taskQueued": "Tarea creada y añadida a la cola, esperando inicio.",
      "hint.confirmFlow": "Revisa candidatos y opciones y elige Crear tarea e iniciar o Solo crear tarea. Cancelar o cerrar no crea tarea ni salida.",
      "help.body": "1. Pulsa Nueva tarea, escribe una URL pública en la ventana pequeña y pulsa Escanear / Preexaminar. El escaneo en segundo plano lee robots, la página de entrada, enlaces del mismo origen y una muestra limitada (máx. 3 páginas); no crea tareas, no escribe historial, no rastrea ni descarga todos los recursos. Se puede cancelar.\n2. La misma ventana muestra la URL inicial, páginas/tamaño/tiempo estimados y páginas/recursos candidatos; desmarca lo que no quieras. Configura carpeta (por defecto la carpeta Descargas del sistema), ZIP/carpeta, formato HTML/TXT/MD/JSON, modo de salida y opciones avanzadas plegadas.\n3. Solo Crear tarea e iniciar crea la tarea oficial y comienza el rastreo. Solo crear tarea la deja en cola. Cancelar o cerrar no crea tarea, registro ni salida.\n4. Al terminar, Hash / verificar hash (clic derecho) o Detalles muestra el SHA-256 de cada archivo y del paquete, con copia y verificación frente a un valor esperado.\n5. Menú contextual: Abrir, Abrir carpeta, Pausar/Reanudar, Detener, Eliminar, Ver registro, Hash / verificar hash. La pausa solo se reanuda en esta sesión."
    },
    "ru-RU": {
      "hint.scanEntry": "Вставьте URL публичной HTTP/HTTPS-страницы и нажмите «Сканировать / предскан» — фоновая ограниченная выборка. Сканирование не создаёт задачу, не пишет историю и не запускает обход.",
      "button.createAndStart": "Создать задачу и начать", "button.createOnly": "Только создать задачу", "scan.startUrl": "Начальный URL:", "toast.taskQueued": "Задача создана и поставлена в очередь, ожидает запуска.",
      "hint.confirmFlow": "Проверьте кандидатов и параметры сохранения, затем выберите «Создать задачу и начать» или «Только создать задачу». Отмена или закрытие не создают задачу и результат.",
      "help.body": "1. Нажмите «Новая задача», в маленьком окне введите публичный URL и нажмите «Сканировать / предскан». Фоновое сканирование читает robots, начальную страницу, ссылки того же источника и ограниченную выборку (до 3 страниц); оно не создаёт задачу, не пишет историю, не обходит сайт и не загружает все ресурсы. Сканирование можно отменить.\n2. После этого то же окно показывает начальный URL, оценку страниц/размера/времени и списки страниц/ресурсов-кандидатов; снимите ненужные галочки. Укажите папку, ZIP/папку, формат HTML/TXT/MD/JSON, режим вывода и свёрнутые дополнительные параметры.\n3. Только «Создать задачу и начать» создаёт официальную задачу и запускает обход. «Только создать задачу» лишь добавляет её в очередь. Отмена или закрытие не создают задачу, запись или результат.\n4. После завершения «Хеш / проверить хеш» (контекстное меню) или «Подробнее» показывают SHA-256 каждого файла и архива, с копированием и проверкой ожидаемого значения.\n5. Контекстное меню: Открыть, Открыть папку, Пауза/Продолжить, Остановить, Удалить, Журнал, Хеш / проверить хеш. Пауза действует только в текущем сеансе."
    }
  };
  Object.keys(FINAL).forEach(function (code) {
    window.I18N[code] = Object.assign({}, window.I18N[code] || {}, FINAL[code]);
  });
})();

/* Conservative concurrency controls and portable test-build strings. */
(function () {
  var CONC = {
    "zh-CN": { "field.pageConcurrency": "页面并发（1–8）", "field.resourceConcurrency": "同源资源并发（1–16）" },
    "zh-TW": { "field.pageConcurrency": "頁面並發（1–8）", "field.resourceConcurrency": "同源資源並發（1–16）" },
    "en-US": { "field.pageConcurrency": "Page concurrency (1–8)", "field.resourceConcurrency": "Same-origin resource concurrency (1–16)" },
    "ja-JP": { "field.pageConcurrency": "ページ並列数（1–8）", "field.resourceConcurrency": "同一オリジン資源の並列数（1–16）" },
    "ko-KR": { "field.pageConcurrency": "페이지 동시성(1–8)", "field.resourceConcurrency": "동일 출처 리소스 동시성(1–16)" },
    "fr-FR": { "field.pageConcurrency": "Parallélisme des pages (1–8)", "field.resourceConcurrency": "Parallélisme des ressources de même origine (1–16)" },
    "de-DE": { "field.pageConcurrency": "Seitenparallelität (1–8)", "field.resourceConcurrency": "Parallelität gleicher-Ressourcen (1–16)" },
    "es-ES": { "field.pageConcurrency": "Páginas en paralelo (1–8)", "field.resourceConcurrency": "Recursos del mismo origen en paralelo (1–16)" },
    "ru-RU": { "field.pageConcurrency": "Параллельность страниц (1–8)", "field.resourceConcurrency": "Параллельность ресурсов того же источника (1–16)" }
  };
  Object.keys(CONC).forEach(function (code) {
    window.I18N[code] = Object.assign({}, window.I18N[code] || {}, CONC[code]);
  });
})();

/* App maintenance controls: restore defaults and clear cache. */
(function () {
  var MAINT = {
    "zh-CN": { "settings.restoreDefaults": "恢复默认设置", "settings.clearCache": "清空缓存", "confirm.restoreDefaults": "恢复默认设置？设置（含默认输出目录）将回到系统默认值；任务记录和已生成归档不会被删除。", "confirm.clearCache": "清空缓存？只清理应用目录内的 WebView/临时缓存，不删除设置、任务历史或归档。", "toast.restored": "已恢复默认设置。", "toast.cacheCleared": "已清空缓存（删除 {n} 项）。" },
    "zh-TW": { "settings.restoreDefaults": "恢復預設設定", "settings.clearCache": "清除快取", "confirm.restoreDefaults": "恢復預設設定？設定（含預設輸出資料夾）會回到系統預設；任務記錄與已產生封存不會刪除。", "confirm.clearCache": "清除快取？只清理應用程式目錄內的 WebView/暫存快取，不刪除設定、任務記錄或封存。", "toast.restored": "已恢復預設設定。", "toast.cacheCleared": "已清除快取（刪除 {n} 項）。" },
    "en-US": { "settings.restoreDefaults": "Restore defaults", "settings.clearCache": "Clear cache", "confirm.restoreDefaults": "Restore default settings? Settings (including the default output folder) return to system defaults. Task records and generated archives are not deleted.", "confirm.clearCache": "Clear cache? Only WebView/temp cache inside the app folder is removed; settings, task history and archives are kept.", "toast.restored": "Default settings restored.", "toast.cacheCleared": "Cache cleared ({n} items removed)." },
    "ja-JP": { "settings.restoreDefaults": "既定に戻す", "settings.clearCache": "キャッシュを消去", "confirm.restoreDefaults": "既定の設定に戻しますか？設定（既定の保存先を含む）はシステム既定に戻ります。タスク記録と生成済みアーカイブは削除されません。", "confirm.clearCache": "キャッシュを消去しますか？アプリフォルダー内の WebView/一時キャッシュのみを消去し、設定・タスク履歴・アーカイブは保持します。", "toast.restored": "既定の設定に戻しました。", "toast.cacheCleared": "キャッシュを消去しました（{n} 件削除）。" },
    "ko-KR": { "settings.restoreDefaults": "기본값 복원", "settings.clearCache": "캐시 지우기", "confirm.restoreDefaults": "기본 설정으로 복원할까요? 설정(기본 저장 위치 포함)이 시스템 기본값으로 돌아갑니다. 작업 기록과 생성된 아카이브는 삭제되지 않습니다.", "confirm.clearCache": "캐시를 지울까요? 앱 폴더 안의 WebView/임시 캐시만 지우며 설정, 작업 기록, 아카이브는 유지합니다.", "toast.restored": "기본 설정으로 복원했습니다.", "toast.cacheCleared": "캐시를 지웠습니다({n}개 삭제)." },
    "fr-FR": { "settings.restoreDefaults": "Rétablir les valeurs par défaut", "settings.clearCache": "Vider le cache", "confirm.restoreDefaults": "Rétablir les paramètres par défaut ? Les réglages (dont le dossier de sortie par défaut) reviennent aux valeurs système. Les tâches et archives générées ne sont pas supprimées.", "confirm.clearCache": "Vider le cache ? Seul le cache WebView/temporaire du dossier de l’application est supprimé ; réglages, historique et archives sont conservés.", "toast.restored": "Paramètres par défaut rétablis.", "toast.cacheCleared": "Cache vidé ({n} éléments supprimés)." },
    "de-DE": { "settings.restoreDefaults": "Standard wiederherstellen", "settings.clearCache": "Cache leeren", "confirm.restoreDefaults": "Standardeinstellungen wiederherstellen? Einstellungen (inkl. Standard-Ausgabeordner) kehren zu Systemwerten zurück. Aufgaben und erzeugte Archive bleiben erhalten.", "confirm.clearCache": "Cache leeren? Nur WebView-/Temporärcache im Anwendungsordner wird entfernt; Einstellungen, Aufgabenverlauf und Archive bleiben erhalten.", "toast.restored": "Standardeinstellungen wiederhergestellt.", "toast.cacheCleared": "Cache geleert ({n} Einträge entfernt)." },
    "es-ES": { "settings.restoreDefaults": "Restaurar valores predeterminados", "settings.clearCache": "Vaciar caché", "confirm.restoreDefaults": "¿Restaurar ajustes predeterminados? Los ajustes (incluida la carpeta de salida predeterminada) vuelven a los valores del sistema. Las tareas y archivos generados no se borran.", "confirm.clearCache": "¿Vaciar caché? Solo se elimina la caché WebView/temporal dentro de la carpeta de la aplicación; ajustes, historial y archivos se conservan.", "toast.restored": "Ajustes predeterminados restaurados.", "toast.cacheCleared": "Caché vaciada ({n} elementos eliminados)." },
    "ru-RU": { "settings.restoreDefaults": "Сбросить настройки", "settings.clearCache": "Очистить кэш", "confirm.restoreDefaults": "Восстановить настройки по умолчанию? Настройки (включая папку вывода) вернутся к системным значениям. Задачи и созданные архивы не удаляются.", "confirm.clearCache": "Очистить кэш? Удаляется только WebView/временный кэш внутри папки приложения; настройки, история задач и архивы сохраняются.", "toast.restored": "Настройки по умолчанию восстановлены.", "toast.cacheCleared": "Кэш очищен (удалено {n})." }
  };
  Object.keys(MAINT).forEach(function (code) {
    window.I18N[code] = Object.assign({}, window.I18N[code] || {}, MAINT[code]);
  });
})();

/* v0.9.0: standard vs full/experimental mode, engines, and classified error messages. */
(function () {
  var V070 = {
    "zh-CN": {
      "settings.fullMode": "满血 / 实验模式", "settings.enableFullMode": "启用满血 / 实验模式（需确认风险）",
      "settings.fullModeHint": "默认标准静态模式：httpx + protego + trafilatura + lxml，遵守 robots、同源限制、默认 1.5 秒限速，去广告/侧栏/评论，保留同源样式或纯净阅读，输出 HTML/TXT/MD/JSON、文件夹/ZIP 并支持哈希校验。",
      "settings.fullModeRisk": "实验模式的风险：外部镜像引擎、公开页 JS 渲染、忽略 robots、低间隔或高并发可能违反站点条款/版权或触发限流、封禁；仅用于你有权访问的公开页面，不提供验证码/登录/付费墙/DRM 绕过，由使用者自行承担全部责任。",
      "settings.ignoreRobots": "忽略 robots.txt（实验，默认关闭；需自行承担合规风险）", "settings.keepImages": "保留同源图片", "settings.keepFonts": "保留同源字体",
      "field.crawlEngine": "抓取引擎", "field.externalOutputMode": "外部引擎输出方式", "field.externalEngine": "外部镜像引擎", "field.externalPath": "wget / HTTrack exe 路径", "field.browserPath": "Edge / Chrome exe 路径",
      "engine.static": "内置静态引擎（默认）", "engine.external": "外部镜像引擎（wget / HTTrack）", "engine.browser": "公开页浏览器渲染引擎（实验）", "engine.outputProcess": "继续现有清洗 / 打包 / 哈希", "engine.outputMirror": "纯镜像保留（原始文件夹）",
      "button.detect": "检测", "confirm.fullMode": "启用满血/实验模式并确认风险？高并发、低于 1.5 秒间隔、忽略 robots、外部镜像或浏览器渲染可能违反站点条款并触发限流/封禁；请只抓取你有权访问的公开页面，不绕过验证码/登录/付费墙/DRM，全部风险由你自行承担。",
      "toast.engineDetected": "已检测到：{path}", "toast.engineNotFound": "未找到 {name}，请手动填写已安装程序的完整路径（本软件不捆绑外部工具）。",
      "details.engine": "抓取引擎",
      "error.full_mode_required": "该选项需要先在设置中启用满血/实验模式并确认风险。", "error.external_missing": "外部引擎路径无效；请填写已安装的 wget/HTTrack exe 或点“检测”。", "error.browser_missing": "未找到浏览器；请在设置中填写已安装的 Edge/Chrome exe 路径。", "error.browser_failed": "浏览器渲染公开页失败；页面可能需要登录/验证码或加载超时，本软件不会绕过。", "error.engine_invalid": "抓取引擎配置无效，请检查设置。", "error.invalid_url": "网址无效；请输入公开的 http(s) 页面地址。", "error.private_address": "内网/本机/不安全地址已拒绝；只能抓取公开可访问页面。", "error.dns": "域名解析失败，请检查网址或网络。", "error.timeout": "请求超时，请稍后重试或检查网络。", "error.tls": "TLS/证书校验失败，已停止连接。", "error.robots_denied": "robots.txt 禁止抓取该页面，已遵守并停止。", "error.robots_unavailable": "robots.txt 获取失败，出于合规已停止；可稍后重试（实验模式可显式选择忽略）。", "error.captcha_waf": "站点可能要求验证码、登录或 WAF 拦截；本软件不提供绕过。", "error.login_paywall": "页面可能需要登录或付费订阅；本软件不绕过。", "error.rate_limited": "站点限流（429），请降低并发/提高间隔或稍后重试。", "error.service_unavailable": "站点暂时不可用（503），请稍后重试。", "error.forbidden": "站点拒绝访问（403），请确认页面公开可访问。", "error.non_html": "未获得可用 HTML 页面（可能是非 HTML/空页/需 JS 渲染）。", "error.redirect_out_of_scope": "重定向超出同源/路径范围，已停止。", "error.needs_js": "页面可能需要 JavaScript 渲染；可在满血/实验模式配置本机浏览器引擎重试。", "error.external_failed": "外部镜像引擎执行失败，请查看日志与工具输出。", "error.external_empty": "外部引擎没有产生文件，请检查路径、授权和参数兼容性。", "error.external_no_html": "镜像中没有可供清洗的 HTML 页面。", "error.cancelled": "操作已取消。", "error.generic": "操作失败，请查看日志了解详情。",
      "about.body": "StaticSiteArchiver v0.9.1 满血开源版\nMIT License · 开源软件\n\n默认标准静态模式：httpx + protego + trafilatura + lxml，遵守 robots、同源限制与 1.5 秒限速，去广告/侧栏/评论，支持完整离线样式或纯净阅读、HTML/TXT/MD/JSON、文件夹/ZIP 与 SHA-256 校验。\n\n满血/实验模式需显式确认风险：可配置外部 wget/HTTrack 镜像引擎、本机 Edge/Chrome headless 渲染公开页、忽略 robots（默认关）和高并发/低间隔。仅用于公开可访问页面；不绕过登录/验证码/付费墙/DRM，不提供或分发外部工具，风险由使用者自担。\n\n完整条款见 LICENSE、DISCLAIMER.md 与 THIRD_PARTY_NOTICES.md。",
      "help.body": "1. 新建任务先扫描/预扫描（不创建任务、不写历史、不抓取），结果窗口展示预计页数/体积/耗时与候选页面/资源；确认后点“创建任务并开始”或“仅创建任务”，取消或关闭不产生记录/输出。\n2. 默认标准静态模式：httpx + protego + trafilatura + lxml，遵守 robots、同源、1.5 秒基准限速；默认页面并发 1、同源资源并发 4，可调。支持去广告/侧栏/评论、完整离线样式/纯净阅读、HTML/TXT/MD/JSON、文件夹/ZIP、逐文件和整包 SHA-256/预期值校验。\n3. 满血/实验模式在设置中显式开启并确认风险后可用：抓取引擎可选内置静态、外部镜像引擎（填写本机已安装 wget/HTTrack exe 路径，纯镜像保留或继续清洗/打包/哈希）或公开页浏览器渲染（填写本机 Edge/Chrome exe 路径，headless 新配置，不登录）。可选忽略 robots（默认关）、低于 1.5 秒间隔或更高并发；所有实验选择会写入任务/应用日志。\n4. 外部工具及各自许可证（wget/HTTrack GPL、SingleFile AGPL 等）由用户自行安装/授权，本软件不捆绑二进制；不绕过验证码/登录/付费墙/DRM，高并发/低间隔/忽略 robots 的合规与限流风险由使用者自行承担。\n5. 完成后右键“哈希/校验哈希”或详情可复制每个生成文件及整包 SHA-256，并输入预期值校验。右键菜单：打开、打开所在目录、暂停/继续、停止、删除、查看日志、哈希/校验哈希。\n6. 默认输出当前用户系统下载目录；设置可恢复默认设置/清空缓存；便携更新只清理应用自身目录残留并保护 data 与外部归档。"
    },
    "zh-TW": {
      "settings.fullMode": "滿血 / 實驗模式", "settings.enableFullMode": "啟用滿血 / 實驗模式（需確認風險）",
      "settings.fullModeHint": "預設標準靜態模式：httpx + protego + trafilatura + lxml，遵守 robots、同源限制、預設 1.5 秒限速，去廣告/側欄/留言，保留同源樣式或純淨閱讀，輸出 HTML/TXT/MD/JSON、資料夾/ZIP 與雜湊校驗。",
      "settings.fullModeRisk": "實驗模式風險：外部鏡像引擎、公開頁 JS 渲染、忽略 robots、低間隔或高並發可能違反站點條款/著作權或觸發限流、封禁；僅用於你有權存取之公開頁面，不提供驗證碼/登入/付費牆/DRM 繞過，由使用者自行承擔全部責任。",
      "settings.ignoreRobots": "忽略 robots.txt（實驗，預設關閉；需自負合規風險）", "settings.keepImages": "保留同源圖片", "settings.keepFonts": "保留同源字型",
      "field.crawlEngine": "抓取引擎", "field.externalOutputMode": "外部引擎輸出方式", "field.externalEngine": "外部鏡像引擎", "field.externalPath": "wget / HTTrack exe 路徑", "field.browserPath": "Edge / Chrome exe 路徑",
      "engine.static": "內建靜態引擎（預設）", "engine.external": "外部鏡像引擎（wget / HTTrack）", "engine.browser": "公開頁瀏覽器渲染引擎（實驗）", "engine.outputProcess": "繼續現有清洗 / 打包 / 雜湊", "engine.outputMirror": "純鏡像保留（原始資料夾）",
      "button.detect": "偵測", "confirm.fullMode": "啟用滿血/實驗模式並確認風險？高並發、低於 1.5 秒間隔、忽略 robots、外部鏡像或瀏覽器渲染可能違反站點條款並觸發限流/封禁；請只抓取你有權存取之公開頁面，不繞過驗證碼/登入/付費牆/DRM，全部風險由你自行承擔。",
      "toast.engineDetected": "已偵測到：{path}", "toast.engineNotFound": "找不到 {name}，請手動填寫已安裝程式完整路徑（本軟體不捆綁外部工具）。", "details.engine": "抓取引擎",
      "error.full_mode_required": "此選項需先在設定啟用滿血/實驗模式並確認風險。", "error.external_missing": "外部引擎路徑無效；請填寫已安裝的 wget/HTTrack exe 或按「偵測」。", "error.browser_missing": "找不到瀏覽器；請在設定填寫已安裝的 Edge/Chrome exe 路徑。", "error.browser_failed": "瀏覽器渲染公開頁失敗；頁面可能需要登入/驗證碼或逾時，本軟體不繞過。", "error.engine_invalid": "抓取引擎設定無效，請檢查設定。", "error.invalid_url": "網址無效；請輸入公開 http(s) 頁面網址。", "error.private_address": "內網/本機/不安全位址已拒絕；只能抓取公開可存取頁面。", "error.dns": "網域名稱解析失敗，請檢查網址或網路。", "error.timeout": "請求逾時，請稍後重試或檢查網路。", "error.tls": "TLS/憑證校驗失敗，已停止連線。", "error.robots_denied": "robots.txt 禁止抓取此頁面，已遵守並停止。", "error.robots_unavailable": "robots.txt 取得失敗，出於合規已停止；可稍後重試（實驗模式可顯式忽略）。", "error.captcha_waf": "站點可能要求驗證碼、登入或 WAF 攔截；本軟體不提供繞過。", "error.login_paywall": "頁面可能需要登入或付費訂閱；本軟體不繞過。", "error.rate_limited": "站點限流（429），請降低並發/提高間隔或稍後重試。", "error.service_unavailable": "站點暫時不可用（503），請稍後重試。", "error.forbidden": "站點拒絕存取（403），請確認頁面公開可存取。", "error.non_html": "未取得可用 HTML 頁面（可能非 HTML/空頁/需 JS 渲染）。", "error.redirect_out_of_scope": "重定向超出同源/路徑範圍，已停止。", "error.needs_js": "頁面可能需要 JavaScript 渲染；可在滿血/實驗模式設定本機瀏覽器引擎重試。", "error.external_failed": "外部鏡像引擎執行失敗，請查看日誌與工具輸出。", "error.external_empty": "外部引擎沒有產生檔案，請檢查路徑、授權與參數相容性。", "error.external_no_html": "鏡像中沒有可供清洗的 HTML 頁面。", "error.cancelled": "操作已取消。", "error.generic": "操作失敗，請查看日誌了解詳情。",
      "about.body": "StaticSiteArchiver v0.9.1 滿血開源版\nMIT License · 開源軟體\n\n預設標準靜態模式：httpx + protego + trafilatura + lxml，遵守 robots、同源限制與 1.5 秒限速，去廣告/側欄/留言，支援完整離線樣式或純淨閱讀、HTML/TXT/MD/JSON、資料夾/ZIP 與 SHA-256 校驗。\n\n滿血/實驗模式需顯式確認風險：可設定外部 wget/HTTrack 鏡像引擎、本機 Edge/Chrome headless 渲染公開頁、忽略 robots（預設關）與高並發/低間隔。僅用於公開可存取頁面；不繞過登入/驗證碼/付費牆/DRM，不提供或分發外部工具，風險由使用者自擔。\n\n完整條款見 LICENSE、DISCLAIMER.md 與 THIRD_PARTY_NOTICES.md。"
    },
    "en-US": {
      "settings.fullMode": "Full / experimental mode", "settings.enableFullMode": "Enable full / experimental mode (risk confirmation required)",
      "settings.fullModeHint": "Default standard static mode: httpx + protego + trafilatura + lxml, obeying robots, same-origin limits and the default 1.5s pacing, with ad/sidebar/comment removal, complete offline styling or clean reader, HTML/TXT/MD/JSON, folder/ZIP and hash verification.",
      "settings.fullModeRisk": "Experimental risks: external mirror engines, public-page JS rendering, ignoring robots, short intervals or high concurrency may violate site terms/copyright or trigger rate limits/bans. Use only public pages you are entitled to access. No CAPTCHA/login/paywall/DRM bypass; you accept all responsibility.",
      "settings.ignoreRobots": "Ignore robots.txt (experimental, off by default; compliance risk is yours)", "settings.keepImages": "Keep same-origin images", "settings.keepFonts": "Keep same-origin fonts",
      "field.crawlEngine": "Crawl engine", "field.externalOutputMode": "External engine output", "field.externalEngine": "External mirror engine", "field.externalPath": "wget / HTTrack exe path", "field.browserPath": "Edge / Chrome exe path",
      "engine.static": "Built-in static engine (default)", "engine.external": "External mirror engine (wget / HTTrack)", "engine.browser": "Public-page browser renderer (experimental)", "engine.outputProcess": "Continue existing cleaning / packaging / hashing", "engine.outputMirror": "Keep raw mirror folder",
      "button.detect": "Detect", "confirm.fullMode": "Enable full/experimental mode and confirm the risk? High concurrency, sub-1.5s intervals, ignoring robots, external mirroring or headless rendering may violate site terms and trigger rate limits/bans. Crawl only public pages you are entitled to access; no CAPTCHA/login/paywall/DRM bypass; you accept all risk.",
      "toast.engineDetected": "Detected: {path}", "toast.engineNotFound": "{name} was not found. Enter the installed executable path manually (no external tool is bundled).", "details.engine": "Crawl engine",
      "error.full_mode_required": "Enable the full/experimental mode and confirm the risk in Settings first.", "error.external_missing": "External engine path is invalid. Enter an installed wget/HTTrack exe or click Detect.", "error.browser_missing": "Browser not found. Enter the installed Edge/Chrome exe path in Settings.", "error.browser_failed": "Headless browser failed to render the public page; it may need login/CAPTCHA or timed out. Nothing is bypassed.", "error.engine_invalid": "Invalid crawl engine configuration. Check Settings.", "error.invalid_url": "Invalid URL. Enter a public http(s) page address.", "error.private_address": "Private, loopback or unsafe addresses are rejected; only public pages are allowed.", "error.dns": "DNS lookup failed. Check the URL or network.", "error.timeout": "The request timed out. Retry later or check the network.", "error.tls": "TLS/certificate verification failed; the connection was stopped.", "error.robots_denied": "robots.txt disallows this page; the crawler stopped as required.", "error.robots_unavailable": "robots.txt could not be fetched, so the crawl stopped for compliance; retry later (ignoring robots is an explicit experimental option).", "error.captcha_waf": "The site may require a CAPTCHA/login or block automated access (WAF). This app does not bypass it.", "error.login_paywall": "The page may require login or a paid subscription; this is not bypassed.", "error.rate_limited": "The site is rate limiting requests (429). Lower concurrency/increase interval or retry later.", "error.service_unavailable": "The site is temporarily unavailable (503). Retry later.", "error.forbidden": "The site returned 403 Forbidden. Confirm the page is public.", "error.non_html": "No usable HTML page was returned (non-HTML/empty/needs JS rendering).", "error.redirect_out_of_scope": "The redirect left the same-origin/path scope; stopped.", "error.needs_js": "The page may need JavaScript rendering; configure the local browser engine in full/experimental mode and retry.", "error.external_failed": "The external mirror engine failed. Check the log and tool output.", "error.external_empty": "The external engine produced no files. Check path, license and option compatibility.", "error.external_no_html": "The mirror contains no HTML page to clean.", "error.cancelled": "Operation cancelled.", "error.generic": "Operation failed. See the log for details.",
      "about.body": "StaticSiteArchiver v0.9.1 Full Open-Source Edition\nMIT License · open source\n\nDefault standard static mode: httpx + protego + trafilatura + lxml, obeying robots, same-origin limits and 1.5s pacing, removing ads/sidebars/comments, supporting complete offline styling or clean reader, HTML/TXT/MD/JSON, folder/ZIP and SHA-256 verification.\n\nFull/experimental mode requires explicit risk confirmation: external wget/HTTrack mirror engine, local Edge/Chrome headless rendering of public pages, ignoring robots (off by default), high concurrency/low interval. Public pages only; no login/CAPTCHA/paywall/DRM bypass; external tools are not bundled and all risk is the user's.\n\nSee LICENSE, DISCLAIMER.md and THIRD_PARTY_NOTICES.md."
    },
    "ja-JP": {
      "settings.fullMode": "フル / 実験モード", "settings.enableFullMode": "フル / 実験モードを有効化（リスク確認必須）",
      "settings.fullModeHint": "既定の標準静的モード：httpx + protego + trafilatura + lxml。robots・同一オリジン・1.5 秒間隔を遵守し、広告/サイドバー/コメント除去、完全オフライン表示またはクリーンリーダー、HTML/TXT/MD/JSON、フォルダー/ZIP、SHA-256 検証に対応。",
      "settings.fullModeRisk": "実験モードのリスク：外部ミラーエンジン、公開ページの JS レンダリング、robots 無視、短い間隔や高並列はサイト規約/著作権違反やレート制限・BAN を招く可能性があります。アクセス権のある公開ページのみに使用し、CAPTCHA/ログイン/ペイウォール/DRM の回避は提供しません。責任は利用者にあります。",
      "settings.ignoreRobots": "robots.txt を無視（実験・既定オフ、コンプライアンス責任は利用者）", "settings.keepImages": "同一オリジン画像を保持", "settings.keepFonts": "同一オリジンフォントを保持",
      "field.crawlEngine": "クロールエンジン", "field.externalOutputMode": "外部エンジン出力", "field.externalEngine": "外部ミラーエンジン", "field.externalPath": "wget / HTTrack exe パス", "field.browserPath": "Edge / Chrome exe パス",
      "engine.static": "内蔵静的エンジン（既定）", "engine.external": "外部ミラーエンジン（wget / HTTrack）", "engine.browser": "公開ページブラウザーレンダラー（実験）", "engine.outputProcess": "既存のクリーン/パッケージ/ハッシュを続行", "engine.outputMirror": "純粋なミラーを保持（フォルダー）",
      "button.detect": "検出", "confirm.fullMode": "フル/実験モードを有効にしリスクを確認しますか？高並列・1.5 秒未満の間隔・robots 無視・外部ミラー・ブラウザーレンダリングは規約違反やレート制限/BAN を招く可能性があります。アクセス権のある公開ページのみを対象とし、CAPTCHA/ログイン/ペイウォール/DRM は回避しません。すべてのリスクは利用者が負います。",
      "toast.engineDetected": "検出しました：{path}", "toast.engineNotFound": "{name} が見つかりません。インストール済み exe のフルパスを手動で入力してください（外部ツールは同梱しません）。", "details.engine": "クロールエンジン",
      "error.full_mode_required": "この機能は設定でフル/実験モードを有効にしリスクを確認する必要があります。", "error.external_missing": "外部エンジンのパスが無効です。インストール済みの wget/HTTrack exe を入力するか検出を押してください。", "error.browser_missing": "ブラウザーが見つかりません。設定で Edge/Chrome exe のパスを入力してください。", "error.browser_failed": "ブラウザーによる公開ページの描画に失敗しました。ログイン/検証コードやタイムアウトの可能性がありますが、回避しません。", "error.engine_invalid": "クロールエンジンの設定が無効です。設定を確認してください。", "error.invalid_url": "URL が無効です。公開 http(s) ページの URL を入力してください。", "error.private_address": "内部/ローカル/安全でないアドレスは拒否されます。公開ページのみ対象です。", "error.dns": "DNS 解決に失敗しました。URL またはネットワークを確認してください。", "error.timeout": "タイムアウトしました。後で再試行するかネットワークを確認してください。", "error.tls": "TLS/証明書検証に失敗したため接続を停止しました。", "error.robots_denied": "robots.txt がこのページを禁止しているため停止しました。", "error.robots_unavailable": "robots.txt を取得できないためコンプライアンス上停止しました。再試行してください（robots 無視は実験オプション）。", "error.captcha_waf": "CAPTCHA/ログインまたは WAF ブロックの可能性があります。本アプリは回避しません。", "error.login_paywall": "ログインまたは有料購読が必要な可能性があります。回避しません。", "error.rate_limited": "サイトがレート制限中です（429）。並列を下げ間隔を延ばすか、後で再試行してください。", "error.service_unavailable": "サイトが一時的に利用できません（503）。後で再試行してください。", "error.forbidden": "403 Forbidden が返されました。公開ページか確認してください。", "error.non_html": "利用可能な HTML ページを取得できませんでした（非 HTML/空/JS 描画が必要）。", "error.redirect_out_of_scope": "リダイレクトが同一オリジン/パス範囲外のため停止しました。", "error.needs_js": "JavaScript レンダリングが必要な可能性があります。フル/実験モードのローカルブラウザーエンジンを設定して再試行してください。", "error.external_failed": "外部ミラーエンジンの実行に失敗しました。ログとツール出力を確認してください。", "error.external_empty": "外部エンジンがファイルを生成しませんでした。パス・ライセンス・オプションを確認してください。", "error.external_no_html": "ミラーにクリーン可能な HTML ページがありません。", "error.cancelled": "操作はキャンセルされました。", "error.generic": "操作に失敗しました。詳細はログを確認してください。",
      "about.body": "StaticSiteArchiver v0.9.1 Full Open-Source Edition\nMIT License · オープンソース\n\n既定の標準静的モード：httpx + protego + trafilatura + lxml。robots・同一オリジン・1.5 秒間隔を遵守し、広告/サイドバー/コメント除去、完全オフライン表示またはクリーンリーダー、HTML/TXT/MD/JSON、フォルダー/ZIP、SHA-256 検証に対応。\n\nフル/実験モードはリスク確認が必要：外部 wget/HTTrack ミラー、ローカル Edge/Chrome headless による公開ページ描画、robots 無視（既定オフ）、高並列/短間隔。公開ページ専用でログイン/CAPTCHA/ペイウォール/DRM 回避なし。外部ツールは同梱せず、リスクは利用者が負います。\n\nLICENSE、DISCLAIMER.md、THIRD_PARTY_NOTICES.md を参照。",
      "help.body": "1. 新規タスクはまずスキャン/事前スキャン（タスク作成・履歴保存・クロールなし）。推定ページ数/サイズ/時間と候補ページ/リソースを確認し、「タスクを作成して開始」または「タスクのみ作成」を押します。キャンセル/閉じるでは記録も出力も残りません。\n2. 既定の標準静的モード：httpx + protego + trafilatura + lxml、robots/同一オリジン/1.5 秒基準を遵守。ページ並列 1・リソース並列 4 を調整可能。広告/サイドバー/コメント除去、完全オフライン/クリーンリーダー、HTML/TXT/MD/JSON、フォルダー/ZIP、ファイル別/アーカイブ SHA-256 検証。\n3. 設定でフル/実験モードを有効にしリスク確認すると、外部ミラーエンジン（ローカルにインストール済みの wget/HTTrack exe のパスを入力、純ミラー保持または既存のクリーン/パッケージ/ハッシュを続行）や公開ページのブラウザーレンダリング（ローカル Edge/Chrome exe、headless 新規設定、ログインなし）を選択可能。robots 無視（既定オフ）、1.5 秒未満の間隔、高並列も選択可能で、選択内容はタスク/アプリログに記録されます。\n4. 外部ツールと各ライセンス（wget/HTTrack GPL、SingleFile AGPL など）は利用者がインストール/許諾し、本アプリはバイナリを同梱しません。CAPTCHA/ログイン/ペイウォール/DRM の回避は提供しません。高並列/短間隔/robots 無視のリスクは利用者が負います。\n5. 完了後は右クリックの「ハッシュ / ハッシュ検証」または詳細で各ファイル/アーカイブの SHA-256 をコピーし、期待値と比較できます。右クリック: 開く、フォルダーを開く、一時停止/再開、停止、削除、ログ、ハッシュ / ハッシュ検証。\n6. 既定の保存先はシステムのダウンロードフォルダー。設定から既定に戻す/キャッシュ消去が可能。ポータブル更新はアプリ自身のフォルダーのみを整理し data と外部アーカイブを保護します。"
    },
    "ko-KR": {
      "settings.fullMode": "풀 / 실험 모드", "settings.enableFullMode": "풀 / 실험 모드 활성화(위험 확인 필요)",
      "settings.fullModeHint": "기본 표준 정적 모드: httpx + protego + trafilatura + lxml, robots·동일 출처·기본 1.5초 간격 준수, 광고/사이드바/댓글 제거, 완전 오프라인 스타일 또는 클린 리더, HTML/TXT/MD/JSON, 폴더/ZIP 및 해시 검증 지원.",
      "settings.fullModeRisk": "실험 모드 위험: 외부 미러 엔진, 공개 페이지 JS 렌더링, robots 무시, 짧은 간격이나 높은 동시성은 사이트 약관/저작권 위반 또는 속도 제한/차단을 유발할 수 있습니다. 접근 권한이 있는 공개 페이지만 사용하세요. CAPTCHA/로그인/유료장벽/DRM 우회를 제공하지 않으며 모든 책임은 사용자에게 있습니다.",
      "settings.ignoreRobots": "robots.txt 무시(실험, 기본 꺼짐; 준수 위험은 사용자 부담)", "settings.keepImages": "동일 출처 이미지 유지", "settings.keepFonts": "동일 출처 글꼴 유지",
      "field.crawlEngine": "크롤링 엔진", "field.externalOutputMode": "외부 엔진 출력 방식", "field.externalEngine": "외부 미러 엔진", "field.externalPath": "wget / HTTrack exe 경로", "field.browserPath": "Edge / Chrome exe 경로",
      "engine.static": "내장 정적 엔진(기본)", "engine.external": "외부 미러 엔진(wget / HTTrack)", "engine.browser": "공개 페이지 브라우저 렌더러(실험)", "engine.outputProcess": "기존 정리/패키징/해시 계속", "engine.outputMirror": "순수 미러 폴더 유지",
      "button.detect": "탐지", "confirm.fullMode": "풀/실험 모드를 활성화하고 위험을 확인하시겠습니까? 높은 동시성, 1.5초 미만 간격, robots 무시, 외부 미러링 또는 headless 렌더링은 사이트 약관 위반과 속도 제한/차단을 유발할 수 있습니다. 권한이 있는 공개 페이지만 크롤링하고 CAPTCHA/로그인/유료장벽/DRM을 우회하지 마세요. 모든 위험은 사용자가 부담합니다.",
      "toast.engineDetected": "탐지됨: {path}", "toast.engineNotFound": "{name}을(를) 찾지 못했습니다. 설치된 exe의 전체 경로를 직접 입력하세요(외부 도구는 번들되지 않음).", "details.engine": "크롤링 엔진",
      "error.full_mode_required": "이 옵션은 설정에서 풀/실험 모드를 활성화하고 위험을 확인해야 합니다.", "error.external_missing": "외부 엔진 경로가 잘못되었습니다. 설치된 wget/HTTrack exe를 입력하거나 탐지를 누르세요.", "error.browser_missing": "브라우저를 찾지 못했습니다. 설정에서 Edge/Chrome exe 경로를 입력하세요.", "error.browser_failed": "브라우저가 공개 페이지 렌더링에 실패했습니다. 로그인/CAPTCHA 또는 시간 초과일 수 있으며 우회하지 않습니다.", "error.engine_invalid": "크롤링 엔진 설정이 잘못되었습니다. 설정을 확인하세요.", "error.invalid_url": "URL이 잘못되었습니다. 공개 http(s) 페이지 주소를 입력하세요.", "error.private_address": "내부/로컬/안전하지 않은 주소는 거부됩니다. 공개 페이지만 가능합니다.", "error.dns": "DNS 조회 실패. URL 또는 네트워크를 확인하세요.", "error.timeout": "요청 시간 초과. 나중에 다시 시도하거나 네트워크를 확인하세요.", "error.tls": "TLS/인증서 검증 실패로 연결을 중지했습니다.", "error.robots_denied": "robots.txt가 이 페이지를 금지하여 중지했습니다.", "error.robots_unavailable": "robots.txt를 가져오지 못해 준수상 중지했습니다. 나중에 다시 시도하세요(robots 무시는 실험 옵션).", "error.captcha_waf": "CAPTCHA/로그인 또는 WAF 차단이 필요할 수 있습니다. 이 앱은 우회하지 않습니다.", "error.login_paywall": "로그인 또는 유료 구독이 필요할 수 있으며 우회하지 않습니다.", "error.rate_limited": "사이트가 속도 제한 중입니다(429). 동시성을 낮추거나 간격을 늘리거나 나중에 다시 시도하세요.", "error.service_unavailable": "사이트가 일시적으로 사용할 수 없습니다(503). 나중에 다시 시도하세요.", "error.forbidden": "사이트가 403 Forbidden을 반환했습니다. 공개 페이지인지 확인하세요.", "error.non_html": "사용 가능한 HTML 페이지를 받지 못했습니다(비HTML/빈 페이지/JS 렌더링 필요).", "error.redirect_out_of_scope": "리디렉션이 동일 출처/경로 범위를 벗어나 중지했습니다.", "error.needs_js": "JavaScript 렌더링이 필요할 수 있습니다. 풀/실험 모드에서 로컬 브라우저 엔진을 설정해 다시 시도하세요.", "error.external_failed": "외부 미러 엔진 실행 실패. 로그와 도구 출력을 확인하세요.", "error.external_empty": "외부 엔진이 파일을 만들지 않았습니다. 경로/라이선스/옵션 호환성을 확인하세요.", "error.external_no_html": "미러에 정리할 HTML 페이지가 없습니다.", "error.cancelled": "작업이 취소되었습니다.", "error.generic": "작업 실패. 자세한 내용은 로그를 확인하세요.",
      "about.body": "StaticSiteArchiver v0.9.1 풀 오픈소스 에디션\nMIT License · 오픈소스\n\n기본 표준 정적 모드: httpx + protego + trafilatura + lxml, robots·동일 출처·1.5초 간격 준수, 광고/사이드바/댓글 제거, 완전 오프라인 스타일 또는 클린 리더, HTML/TXT/MD/JSON, 폴더/ZIP, SHA-256 검증.\n\n풀/실험 모드는 명시적 위험 확인 필요: 외부 wget/HTTrack 미러, 로컬 Edge/Chrome headless 공개 페이지 렌더링, robots 무시(기본 꺼짐), 높은 동시성/짧은 간격. 공개 페이지만, 로그인/CAPTCHA/유료장벽/DRM 우회 없음, 외부 도구 미번들, 모든 위험은 사용자 부담.\n\nLICENSE, DISCLAIMER.md, THIRD_PARTY_NOTICES.md 참조."
    },
    "fr-FR": {
      "settings.fullMode": "Mode complet / expérimental", "settings.enableFullMode": "Activer le mode complet / expérimental (confirmation du risque requise)",
      "settings.fullModeHint": "Mode statique standard par défaut : httpx + protego + trafilatura + lxml, respect de robots, même origine et intervalle 1,5 s, suppression pub/barres latérales/commentaires, style hors ligne complet ou lecture épurée, HTML/TXT/MD/JSON, dossier/ZIP et vérification SHA-256.",
      "settings.fullModeRisk": "Risques expérimentaux : moteur miroir externe, rendu JS de pages publiques, ignorer robots, intervalles courts ou forte concurrence peuvent violer les conditions du site/le droit d’auteur ou déclencher limitation/bannissement. Utilisez seulement des pages publiques auxquelles vous avez droit. Aucun contournement CAPTCHA/connexion/paywall/DRM ; vous assumez toute la responsabilité.",
      "settings.ignoreRobots": "Ignorer robots.txt (expérimental, désactivé par défaut ; risque de conformité à votre charge)", "settings.keepImages": "Conserver les images de même origine", "settings.keepFonts": "Conserver les polices de même origine",
      "field.crawlEngine": "Moteur d’exploration", "field.externalOutputMode": "Sortie du moteur externe", "field.externalEngine": "Moteur miroir externe", "field.externalPath": "Chemin wget / HTTrack exe", "field.browserPath": "Chemin Edge / Chrome exe",
      "engine.static": "Moteur statique intégré (par défaut)", "engine.external": "Moteur miroir externe (wget / HTTrack)", "engine.browser": "Rendu navigateur de pages publiques (expérimental)", "engine.outputProcess": "Poursuivre nettoyage / empaquetage / hachage existants", "engine.outputMirror": "Conserver le miroir brut (dossier)",
      "button.detect": "Détecter", "confirm.fullMode": "Activer le mode complet/expérimental et confirmer le risque ? Forte concurrence, intervalles <1,5 s, ignorer robots, miroir externe ou rendu headless peuvent violer les conditions et déclencher limitation/bannissement. N’explorez que des pages publiques autorisées ; aucun contournement CAPTCHA/connexion/paywall/DRM ; vous assumez tout risque.",
      "toast.engineDetected": "Détecté : {path}", "toast.engineNotFound": "{name} introuvable. Saisissez le chemin complet de l’exécutable installé (aucun outil externe n’est fourni).", "details.engine": "Moteur d’exploration",
      "error.full_mode_required": "Activez d’abord le mode complet/expérimental et confirmez le risque dans les réglages.", "error.external_missing": "Chemin du moteur externe invalide. Saisissez un wget/HTTrack exe installé ou cliquez Détecter.", "error.browser_missing": "Navigateur introuvable. Saisissez le chemin Edge/Chrome exe dans les réglages.", "error.browser_failed": "Le navigateur n’a pas pu rendre la page publique ; connexion/CAPTCHA ou délai possible. Aucun contournement.", "error.engine_invalid": "Configuration du moteur invalide. Vérifiez les réglages.", "error.invalid_url": "URL invalide. Saisissez une adresse de page publique http(s).", "error.private_address": "Les adresses privées, locales ou dangereuses sont refusées ; pages publiques uniquement.", "error.dns": "Échec DNS. Vérifiez l’URL ou le réseau.", "error.timeout": "Délai dépassé. Réessayez plus tard ou vérifiez le réseau.", "error.tls": "Échec TLS/certificat ; connexion arrêtée.", "error.robots_denied": "robots.txt interdit cette page ; arrêt conforme.", "error.robots_unavailable": "robots.txt inaccessible ; arrêt par prudence. Réessayez (ignorer robots est une option expérimentale explicite).", "error.captcha_waf": "CAPTCHA/connexion ou blocage WAF possible ; l’application ne contourne pas.", "error.login_paywall": "Connexion ou abonnement payant possible ; non contourné.", "error.rate_limited": "Site limitant les requêtes (429). Réduisez la concurrence/augmentez l’intervalle ou réessayez.", "error.service_unavailable": "Site temporairement indisponible (503). Réessayez.", "error.forbidden": "Le site répond 403 Forbidden. Vérifiez que la page est publique.", "error.non_html": "Aucune page HTML utilisable (non-HTML/vide/rendu JS requis).", "error.redirect_out_of_scope": "Redirection hors du périmètre même origine/chemin ; arrêt.", "error.needs_js": "La page peut nécessiter JavaScript ; configurez le moteur navigateur local en mode complet/expérimental et réessayez.", "error.external_failed": "Échec du moteur miroir externe. Voir journal et sortie de l’outil.", "error.external_empty": "Le moteur externe n’a produit aucun fichier. Vérifiez chemin, licence et options.", "error.external_no_html": "Le miroir ne contient aucune page HTML à nettoyer.", "error.cancelled": "Opération annulée.", "error.generic": "Échec. Consultez le journal pour les détails.",
      "about.body": "StaticSiteArchiver v0.9.1 Édition open source complète\nMIT License · open source\n\nMode statique standard par défaut : httpx + protego + trafilatura + lxml, robots/même origine/1,5 s respectés, suppression pub/barres/commentaires, style hors ligne complet ou lecture épurée, HTML/TXT/MD/JSON, dossier/ZIP, vérification SHA-256.\n\nLe mode complet/expérimental exige une confirmation explicite : miroir externe wget/HTTrack, rendu headless local Edge/Chrome de pages publiques, ignorer robots (désactivé par défaut), forte concurrence/intervalle court. Pages publiques seulement ; pas de contournement connexion/CAPTCHA/paywall/DRM ; outils externes non fournis ; risque à la charge de l’utilisateur.\n\nVoir LICENSE, DISCLAIMER.md et THIRD_PARTY_NOTICES.md."
    },
    "de-DE": {
      "settings.fullMode": "Voll- / Experimentmodus", "settings.enableFullMode": "Voll-/Experimentmodus aktivieren (Risikobestätigung erforderlich)",
      "settings.fullModeHint": "Standard-Statikmodus: httpx + protego + trafilatura + lxml, beachtet robots, gleiche Herkunft und 1,5 s Abstand, entfernt Werbung/Sidebars/Kommentare, vollständiges Offline-Styling oder Lesemodus, HTML/TXT/MD/JSON, Ordner/ZIP und SHA-256-Prüfung.",
      "settings.fullModeRisk": "Experimentelle Risiken: externe Spiegel-Engines, JS-Rendering öffentlicher Seiten, robots ignorieren, kurze Intervalle oder hohe Parallelität können AGB/Urheberrecht verletzen oder Ratenlimits/Sperren auslösen. Nur öffentliche Seiten, auf die Sie zugreifen dürfen. Keine CAPTCHA/Login/Paywall/DRM-Umgehung; volle Verantwortung beim Nutzer.",
      "settings.ignoreRobots": "robots.txt ignorieren (experimentell, standardmäßig aus; Compliance-Risiko bei Ihnen)", "settings.keepImages": "Bilder gleicher Herkunft behalten", "settings.keepFonts": "Schriften gleicher Herkunft behalten",
      "field.crawlEngine": "Crawl-Engine", "field.externalOutputMode": "Ausgabe der externen Engine", "field.externalEngine": "Externe Spiegel-Engine", "field.externalPath": "wget-/HTTrack-EXE-Pfad", "field.browserPath": "Edge-/Chrome-EXE-Pfad",
      "engine.static": "Eingebaute statische Engine (Standard)", "engine.external": "Externe Spiegel-Engine (wget / HTTrack)", "engine.browser": "Browser-Renderer für öffentliche Seiten (experimentell)", "engine.outputProcess": "Bestehende Bereinigung/Verpackung/Hash fortsetzen", "engine.outputMirror": "Rohspiegel-Ordner behalten",
      "button.detect": "Erkennen", "confirm.fullMode": "Voll-/Experimentmodus aktivieren und Risiko bestätigen? Hohe Parallelität, Intervalle unter 1,5 s, robots ignorieren, externes Spiegeln oder Headless-Rendering können AGB verletzen und Limits/Sperren auslösen. Nur öffentliche Seiten, auf die Sie Anspruch haben; keine CAPTCHA/Login/Paywall/DRM-Umgehung; Sie tragen das gesamte Risiko.",
      "toast.engineDetected": "Erkannt: {path}", "toast.engineNotFound": "{name} nicht gefunden. Geben Sie den vollständigen Pfad der installierten EXE manuell an (keine externen Tools im Paket).", "details.engine": "Crawl-Engine",
      "error.full_mode_required": "Diese Option erfordert zuerst Voll-/Experimentmodus und Risikobestätigung in den Einstellungen.", "error.external_missing": "Pfad der externen Engine ungültig. Installierte wget/HTTrack-EXE angeben oder Erkennen klicken.", "error.browser_missing": "Browser nicht gefunden. Edge/Chrome-EXE-Pfad in den Einstellungen angeben.", "error.browser_failed": "Headless-Browser konnte die öffentliche Seite nicht rendern; ggf. Login/CAPTCHA oder Timeout. Nichts wird umgangen.", "error.engine_invalid": "Ungültige Crawl-Engine-Konfiguration. Einstellungen prüfen.", "error.invalid_url": "Ungültige URL. Öffentliche http(s)-Seitenadresse eingeben.", "error.private_address": "Private, lokale oder unsichere Adressen werden abgelehnt; nur öffentliche Seiten.", "error.dns": "DNS-Auflösung fehlgeschlagen. URL oder Netzwerk prüfen.", "error.timeout": "Zeitüberschreitung. Später erneut versuchen oder Netzwerk prüfen.", "error.tls": "TLS-/Zertifikatfehler; Verbindung gestoppt.", "error.robots_denied": "robots.txt verbietet diese Seite; vorschriftsmäßig gestoppt.", "error.robots_unavailable": "robots.txt nicht abrufbar; aus Compliance gestoppt. Später erneut versuchen (robots ignorieren ist explizite Experimentaloption).", "error.captcha_waf": "CAPTCHA/Login oder WAF-Blockierung möglich; keine Umgehung.", "error.login_paywall": "Login oder Bezahlabo möglicherweise erforderlich; wird nicht umgangen.", "error.rate_limited": "Site begrenzt Anfragen (429). Parallelität senken/Intervall erhöhen oder später versuchen.", "error.service_unavailable": "Site vorübergehend nicht verfügbar (503). Später erneut versuchen.", "error.forbidden": "Site meldet 403 Forbidden. Prüfen, ob die Seite öffentlich ist.", "error.non_html": "Keine nutzbare HTML-Seite erhalten (Nicht-HTML/leer/JS-Rendering nötig).", "error.redirect_out_of_scope": "Weiterleitung außerhalb von Herkunft/Pfadbereich; gestoppt.", "error.needs_js": "Seite benötigt evtl. JavaScript. Lokale Browser-Engine im Voll-/Experimentmodus konfigurieren und erneut versuchen.", "error.external_failed": "Externe Spiegel-Engine fehlgeschlagen. Protokoll und Tool-Ausgabe prüfen.", "error.external_empty": "Externe Engine erzeugte keine Dateien. Pfad, Lizenz und Optionen prüfen.", "error.external_no_html": "Spiegel enthält keine zu bereinigende HTML-Seite.", "error.cancelled": "Vorgang abgebrochen.", "error.generic": "Vorgang fehlgeschlagen. Details im Protokoll.",
      "about.body": "StaticSiteArchiver v0.9.1 Vollständige Open-Source-Edition\nMIT License · Open Source\n\nStandard-Statikmodus: httpx + protego + trafilatura + lxml, robots/gleiche Herkunft/1,5 s, Werbung/Sidebars/Kommentare entfernt, vollständiges Offline-Styling oder Lesemodus, HTML/TXT/MD/JSON, Ordner/ZIP, SHA-256-Prüfung.\n\nVoll-/Experimentmodus erfordert ausdrückliche Risikobestätigung: externe wget/HTTrack-Spiegelung, lokales Edge/Chrome-Headless-Rendering öffentlicher Seiten, robots ignorieren (Standard aus), hohe Parallelität/kurze Intervalle. Nur öffentliche Seiten; keine Login/CAPTCHA/Paywall/DRM-Umgehung; externe Tools nicht enthalten; Risiko beim Nutzer.\n\nSiehe LICENSE, DISCLAIMER.md und THIRD_PARTY_NOTICES.md."
    },
    "es-ES": {
      "settings.fullMode": "Modo completo / experimental", "settings.enableFullMode": "Activar modo completo / experimental (confirmar riesgo)",
      "settings.fullModeHint": "Modo estático estándar por defecto: httpx + protego + trafilatura + lxml, respeta robots, mismo origen y 1,5 s, elimina anuncios/barras laterales/comentarios, estilo sin conexión completo o lectura limpia, HTML/TXT/MD/JSON, carpeta/ZIP y verificación SHA-256.",
      "settings.fullModeRisk": "Riesgos experimentales: motores espejo externos, renderizado JS de páginas públicas, ignorar robots, intervalos cortos o alta concurrencia pueden violar términos/derechos de autor o provocar limitaciones/bloqueos. Use solo páginas públicas a las que tenga derecho. Sin eludir CAPTCHA/inicio de sesión/paywall/DRM; toda la responsabilidad es del usuario.",
      "settings.ignoreRobots": "Ignorar robots.txt (experimental, desactivado por defecto; riesgo de cumplimiento suyo)", "settings.keepImages": "Conservar imágenes del mismo origen", "settings.keepFonts": "Conservar fuentes del mismo origen",
      "field.crawlEngine": "Motor de rastreo", "field.externalOutputMode": "Salida del motor externo", "field.externalEngine": "Motor espejo externo", "field.externalPath": "Ruta wget / HTTrack exe", "field.browserPath": "Ruta Edge / Chrome exe",
      "engine.static": "Motor estático integrado (predeterminado)", "engine.external": "Motor espejo externo (wget / HTTrack)", "engine.browser": "Renderizador de navegador para páginas públicas (experimental)", "engine.outputProcess": "Continuar limpieza / empaquetado / hash existentes", "engine.outputMirror": "Conservar espejo sin procesar (carpeta)",
      "button.detect": "Detectar", "confirm.fullMode": "¿Activar modo completo/experimental y confirmar el riesgo? Alta concurrencia, intervalos <1,5 s, ignorar robots, espejo externo o renderizado headless pueden violar términos y provocar limitaciones/bloqueos. Rastree solo páginas públicas autorizadas; sin eludir CAPTCHA/inicio de sesión/paywall/DRM; asume todo el riesgo.",
      "toast.engineDetected": "Detectado: {path}", "toast.engineNotFound": "No se encontró {name}. Escriba la ruta completa del ejecutable instalado (no se incluyen herramientas externas).", "details.engine": "Motor de rastreo",
      "error.full_mode_required": "Active primero el modo completo/experimental y confirme el riesgo en Ajustes.", "error.external_missing": "Ruta del motor externo no válida. Escriba un wget/HTTrack exe instalado o pulse Detectar.", "error.browser_missing": "Navegador no encontrado. Escriba la ruta Edge/Chrome exe en Ajustes.", "error.browser_failed": "El navegador headless no pudo renderizar la página pública; puede requerir inicio de sesión/CAPTCHA o agotar tiempo. No se elude nada.", "error.engine_invalid": "Configuración de motor no válida. Revise Ajustes.", "error.invalid_url": "URL no válida. Escriba una dirección pública http(s).", "error.private_address": "Se rechazan direcciones privadas, locales o inseguras; solo páginas públicas.", "error.dns": "Error de DNS. Compruebe URL o red.", "error.timeout": "Tiempo agotado. Reintente más tarde o compruebe la red.", "error.tls": "Error TLS/certificado; conexión detenida.", "error.robots_denied": "robots.txt prohíbe esta página; detenido por cumplimiento.", "error.robots_unavailable": "No se pudo obtener robots.txt; detenido por cumplimiento. Reintente (ignorar robots es opción experimental explícita).", "error.captcha_waf": "La página puede requerir CAPTCHA/inicio de sesión o bloqueo WAF; la app no lo elude.", "error.login_paywall": "Puede requerir inicio de sesión o suscripción paga; no se elude.", "error.rate_limited": "El sitio limita peticiones (429). Baje concurrencia/aumente intervalo o reintente más tarde.", "error.service_unavailable": "Sitio temporalmente no disponible (503). Reintente más tarde.", "error.forbidden": "El sitio devolvió 403 Forbidden. Confirme que la página es pública.", "error.non_html": "No se recibió página HTML utilizable (no HTML/vacía/requiere JS).", "error.redirect_out_of_scope": "La redirección salió del mismo origen/ruta; detenido.", "error.needs_js": "La página puede requerir JavaScript; configure el motor de navegador local en modo completo/experimental y reintente.", "error.external_failed": "Falló el motor espejo externo. Revise registro y salida de la herramienta.", "error.external_empty": "El motor externo no produjo archivos. Revise ruta, licencia y opciones.", "error.external_no_html": "El espejo no contiene páginas HTML para limpiar.", "error.cancelled": "Operación cancelada.", "error.generic": "Falló la operación. Vea el registro para detalles.",
      "about.body": "StaticSiteArchiver v0.9.1 Edición open source completa\nMIT License · código abierto\n\nModo estático estándar: httpx + protego + trafilatura + lxml, respeta robots/mismo origen/1,5 s, elimina anuncios/barras/comentarios, estilo sin conexión completo o lectura limpia, HTML/TXT/MD/JSON, carpeta/ZIP y SHA-256.\n\nEl modo completo/experimental exige confirmación explícita de riesgo: espejo externo wget/HTTrack, renderizado headless local Edge/Chrome, ignorar robots (apagado por defecto), alta concurrencia/intervalo corto. Solo páginas públicas; sin eludir inicio de sesión/CAPTCHA/paywall/DRM; herramientas externas no incluidas; riesgo del usuario.\n\nVea LICENSE, DISCLAIMER.md y THIRD_PARTY_NOTICES.md."
    },
    "ru-RU": {
      "settings.fullMode": "Полный / экспериментальный режим", "settings.enableFullMode": "Включить полный/экспериментальный режим (требуется подтверждение риска)",
      "settings.fullModeHint": "Стандартный статический режим по умолчанию: httpx + protego + trafilatura + lxml, соблюдение robots, того же источника и интервала 1,5 с, удаление рекламы/боковых панелей/комментариев, полное офлайн-оформление или чистый режим чтения, HTML/TXT/MD/JSON, папка/ZIP и проверка SHA-256.",
      "settings.fullModeRisk": "Экспериментальные риски: внешние движки-зеркала, JS-рендеринг публичных страниц, игнорирование robots, короткие интервалы или высокая параллельность могут нарушить условия сайта/авторские права и вызвать ограничения/блокировки. Используйте только публичные страницы, к которым у вас есть право доступа. Обход CAPTCHA/входа/платного доступа/DRM не предоставляется; вся ответственность на пользователе.",
      "settings.ignoreRobots": "Игнорировать robots.txt (эксперимент, по умолчанию выкл.; ответственность за соблюдение на вас)", "settings.keepImages": "Сохранять изображения того же источника", "settings.keepFonts": "Сохранять шрифты того же источника",
      "field.crawlEngine": "Движок обхода", "field.externalOutputMode": "Вывод внешнего движка", "field.externalEngine": "Внешний зеркальный движок", "field.externalPath": "Путь к wget / HTTrack exe", "field.browserPath": "Путь к Edge / Chrome exe",
      "engine.static": "Встроенный статический движок (по умолчанию)", "engine.external": "Внешний зеркальный движок (wget / HTTrack)", "engine.browser": "Браузерный рендеринг публичных страниц (эксперимент)", "engine.outputProcess": "Продолжить очистку / упаковку / хеширование", "engine.outputMirror": "Сохранить сырое зеркало (папка)",
      "button.detect": "Найти", "confirm.fullMode": "Включить полный/экспериментальный режим и подтвердить риск? Высокая параллельность, интервалы <1,5 с, игнорирование robots, внешнее зеркало или headless-рендеринг могут нарушить условия сайта и вызвать ограничения/блокировки. Обходите только публичные страницы, на которые у вас есть право; без обхода CAPTCHA/входа/платного доступа/DRM; весь риск на вас.",
      "toast.engineDetected": "Найдено: {path}", "toast.engineNotFound": "{name} не найден. Введите полный путь к установленному exe вручную (внешние инструменты не поставляются).", "details.engine": "Движок обхода",
      "error.full_mode_required": "Для этой опции сначала включите полный/экспериментальный режим и подтвердите риск в настройках.", "error.external_missing": "Неверный путь к внешнему движку. Укажите установленный wget/HTTrack exe или нажмите «Найти».", "error.browser_missing": "Браузер не найден. Укажите путь к Edge/Chrome exe в настройках.", "error.browser_failed": "Headless-браузер не смог отрендерить публичную страницу; возможны вход/CAPTCHA или таймаут. Обход не выполняется.", "error.engine_invalid": "Некорректная конфигурация движка. Проверьте настройки.", "error.invalid_url": "Неверный URL. Введите публичный http(s)-адрес страницы.", "error.private_address": "Частные, локальные и небезопасные адреса отклонены; разрешены только публичные страницы.", "error.dns": "Ошибка DNS. Проверьте URL или сеть.", "error.timeout": "Истекло время ожидания. Повторите позже или проверьте сеть.", "error.tls": "Ошибка TLS/сертификата; соединение остановлено.", "error.robots_denied": "robots.txt запрещает эту страницу; обход остановлен.", "error.robots_unavailable": "Не удалось получить robots.txt; остановлено из соображений соблюдения. Повторите позже (игнорирование robots — явная экспериментальная опция).", "error.captcha_waf": "Возможно, сайт требует CAPTCHA/вход или блокирует WAF; приложение не обходит это.", "error.login_paywall": "Возможно, требуется вход или платная подписка; это не обходится.", "error.rate_limited": "Сайт ограничивает запросы (429). Снизьте параллельность/увеличьте интервал или повторите позже.", "error.service_unavailable": "Сайт временно недоступен (503). Повторите позже.", "error.forbidden": "Сайт вернул 403 Forbidden. Убедитесь, что страница публична.", "error.non_html": "Не получена пригодная HTML-страница (не HTML/пусто/нужен JS).", "error.redirect_out_of_scope": "Редирект вышел за пределы того же источника/пути; остановлено.", "error.needs_js": "Возможно, странице нужен JavaScript; настройте локальный браузерный движок в полном/экспериментальном режиме и повторите.", "error.external_failed": "Внешний зеркальный движок завершился ошибкой. Смотрите журнал и вывод инструмента.", "error.external_empty": "Внешний движок не создал файлов. Проверьте путь, лицензию и совместимость параметров.", "error.external_no_html": "В зеркале нет HTML-страниц для очистки.", "error.cancelled": "Операция отменена.", "error.generic": "Операция не выполнена. Подробности в журнале.",
      "about.body": "StaticSiteArchiver v0.9.1 Full Open-Source Edition\nMIT License · открытый исходный код\n\nСтандартный статический режим: httpx + protego + trafilatura + lxml, соблюдение robots/того же источника/1,5 с, удаление рекламы/боковых панелей/комментариев, полное офлайн-оформление или чистый режим чтения, HTML/TXT/MD/JSON, папка/ZIP, SHA-256.\n\nПолный/экспериментальный режим требует явного подтверждения риска: внешнее зеркало wget/HTTrack, локальный headless Edge/Chrome для публичных страниц, игнорирование robots (по умолчанию выкл.), высокая параллельность/короткий интервал. Только публичные страницы; без обхода входа/CAPTCHA/платного доступа/DRM; внешние инструменты не поставляются; риск на пользователе.\n\nСмотрите LICENSE, DISCLAIMER.md и THIRD_PARTY_NOTICES.md."
    }
  };
  Object.keys(V070).forEach(function (code) {
    window.I18N[code] = Object.assign({}, window.I18N[code] || {}, V070[code]);
  });
})();

/* v0.9.0 local-fingerprint/soft-limit/expert-mode increment (same version app). */
(function () {
  var V071 = {
    "zh-CN": {
      "settings.expertMode": "专家 / 自担责任模式", "settings.enableExpertMode": "启用专家 / 自担责任模式（二次确认）",
      "settings.expertModeHint": "专家模式比满血更宽：显式二次确认后可关闭 robots（默认仍关）、放宽路径前缀/深度/页数（最高 256 层/1,000,000 页）、间隔最低 0.05 秒、页面并发最高 32、资源并发最高 64，仍可使用外部引擎/公开页 JS 渲染；跨站资源只作为引用，不绕过访问控制。",
      "settings.expertModeRisk": "专家模式仍不提供：验证码破解、登录/付费墙/DRM 绕过、伪造身份/指纹、代理池/IP 轮换、WAF 对抗、无限并发/0 间隔攻击、恶意攻击。403/429/503/WAF/验证码/登录页只会提示并退避，不自动破解或换代理重试轰炸。",
      "settings.ignoreRobots": "忽略 robots.txt（仅专家模式；默认关闭；自担合规风险）",
      "confirm.fullMode": "启用满血/实验模式并确认风险？可调并发/间隔（最低 0.1 秒）、使用外部镜像或公开页浏览器渲染；满血仍默认遵守 robots，如需忽略 robots 请另行开启专家/自担责任模式。高并发/低间隔/外部引擎可能违反站点条款并触发限流/封禁；请只抓取你有权访问的公开页面，不绕过验证码/登录/付费墙/DRM，全部风险由你自行承担。",
      "expertConfirm.title": "开启专家 / 自担责任模式", "expertConfirm.risk1": "请仅抓取公开可访问或你自己有权归档的页面；请自行确认目标站条款、robots、版权与当地法律。", "expertConfirm.risk2": "忽略 robots、低间隔（最低 0.05 秒）或高并发（页面最高 32/资源最高 64）可能导致限流、封禁或法律风险，全部由使用者自行承担。作者不提供任何抓取内容，不鼓励绕过访问控制或攻击站点；不提供验证码/登录/付费墙/DRM 绕过、代理池/IP 轮换、WAF 对抗或无限并发的恶意攻击。", "expertConfirm.check": "我已阅读并同意以上风险，仅用于公开可访问或我有权归档的页面", "expertConfirm.logNote": "确认记录只写入本机日志，不上传。", "expertConfirm.ok": "我已理解并启用",
      "actions.retry": "重试 / 重新打包", "details.assetsSummary": "资源结果：成功 {downloaded}，跳过 {skipped}，失败 {failed}（单资源失败只记录日志，不拖死任务；软上限只告警）", "details.assetsSkippedList": "跳过清单（{n}）", "details.assetsFailedList": "失败清单（{n}）", "details.stagingKept": "暂存已保留用于排查（查看日志中的路径）",
      "hash.localNote": "SHA-256 是本次本地产物指纹（文件/整包完整性记录），不是源站/网上官方校验值；无需查找源站哈希。下方输入为可选的“自定义预期值/登记值”，不匹配只提示并写日志，不删除产物、不阻塞导出。", "hash.expectedPlaceholder": "自定义预期值/登记值（SHA-256，可选）", "hash.pass": "通过：与自定义预期值一致", "hash.fail": "不匹配：自定义预期值不同（产物仍保留）",
      "error.expert_mode_required": "该选项需要先在设置中开启专家/自担责任模式并完成二次风险确认。", "error.packaging_failed": "本地打包失败；原始原因在日志中，可能抓取已成功。可查看日志后点“重试 / 重新打包”。", "error.path_too_long": "本地路径/文件名过长；请查看日志中的暂存路径并缩短输出目录后重试。", "error.permission_denied": "Windows 拒绝访问本地输出或暂存目录；请检查权限/占用。", "error.disk_full": "本地磁盘剩余空间不足，无法完成归档。", "error.zip_error": "ZIP 流式写入或 CRC 校验失败；未发布半成品。", "error.out_of_memory": "本地打包时内存不足，请减少并发或关闭占用内存的程序。", "error.resource_download_failed": "部分资源下载失败；任务已继续，详情见成功/跳过/失败清单与日志。",
      "about.body": "StaticSiteArchiver v0.9.1 满血开源版（本地增量更新）\nMIT License · 开源软件\n\n标准静态模式（默认）：httpx + protego + trafilatura + lxml，遵守 robots、同源与 1.5 秒基准限速；去广告/侧栏/评论，保留同源 CSS/图片/字体或纯净阅读，HTML/TXT/MD/JSON、文件夹/ZIP、本地产物 SHA-256。\n\n满血/实验模式需确认风险：外部 wget/HTTrack 镜像、本机 Edge/Chrome headless 公开页渲染、可调并发/间隔（最低 0.1 秒），仍默认遵守 robots。\n\n专家/自担责任模式（默认关闭，需二次确认）：可关闭 robots（默认关）、放宽路径/深度/页数和并发（间隔最低 0.05 秒、页面并发最高 32、资源并发最高 64）。不提供验证码/登录/付费墙/DRM 绕过、代理池/IP 轮换、WAF 对抗或无限并发攻击；仅公开可访问或有权归档页面，风险自担。\n\n所有 SHA-256 仅代表本次本地产物指纹，不是源站官方校验值；自定义预期值仅作登记/比对。详见 LICENSE、DISCLAIMER.md、README 与 CHANGELOG。",
      "help.body": "1. 新建任务先预扫描，确认后创建；标准模式默认遵守 robots、同源、1.5 秒限速（页面并发 1、资源并发 4）。资源数量/大小只做软警告不拦任务，单个资源失败只记录并继续；完成后详情/日志显示成功/跳过/失败清单。\n2. 完整离线样式尽量保留同源 CSS、图片、字体并本地化；去掉广告/推荐/评论/导航/分享/脚本/iframe/表单等无用内容。大资源使用流式 ZIP 和已压缩资源 ZIP_STORED，写文件后关闭句柄，文件夹模式同样可用。\n3. 设置中“满血/实验模式”确认后可选外部 wget/HTTrack、Edge/Chrome headless 渲染和较低间隔/并发（最低 0.1 秒，仍守 robots）。\n4. “专家/自担责任模式”默认关闭，开启须弹窗勾选确认；可放宽深度/页数/路径前缀、更高并发（最高 32/64）和最低 0.05 秒间隔、忽略 robots（默认仍关）。所有选择写入本机日志，不上传；设置可随时关闭。403/429/503/WAF/验证码/登录页只提示并退避，不绕过。\n5. SHA-256 是本次本地产物指纹；完成后可查看/复制每个文件与整包哈希，可选手动输入自定义预期值比对，不一致只提示并写日志、不删除产物；不需要寻找源站/网上哈希。\n6. 本地打包失败不会假报网络错误；错误分类显示本地原因（路径过长/权限/磁盘/ZIP等），提供查看日志与重试/重新打包入口。"
    },
    "zh-TW": {
      "settings.expertMode": "專家 / 自負責任模式", "settings.enableExpertMode": "啟用專家 / 自負責任模式（二次確認）",
      "settings.expertModeHint": "專家模式比滿血更寬：二次確認後可關閉 robots（預設仍關）、放寬路徑前綴/深度/頁數（最高 256 層/1,000,000 頁）、間隔最低 0.05 秒、頁面並發最高 32、資源並發最高 64；仍可用外部引擎/公開頁 JS 渲染。跨站資源只作引用，不繞過存取控制。",
      "settings.expertModeRisk": "專家模式仍不提供：驗證碼破解、登入/付費牆/DRM 繞過、偽造身份/指紋、代理池/IP 輪換、WAF 對抗、無限並發/0 間隔攻擊、惡意攻擊。403/429/503/WAF/驗證碼/登入頁只提示並退避。",
      "settings.ignoreRobots": "忽略 robots.txt（僅專家模式；預設關閉；自負合規風險）",
      "confirm.fullMode": "啟用滿血/實驗模式並確認風險？可調並發/間隔（最低 0.1 秒）、外部鏡像或公開頁瀏覽器渲染；滿血仍預設遵守 robots，如需忽略 robots 請另行開啟專家/自負責任模式。高並發/低間隔/外部引擎可能違反站點條款並觸發限流/封禁；請只抓取你有權存取之公開頁面，不繞過驗證碼/登入/付費牆/DRM，風險自負。",
      "expertConfirm.title": "開啟專家 / 自負責任模式", "expertConfirm.risk1": "請僅抓取公開可存取或你有權封存的頁面；自行確認目標站條款、robots、著作權與當地法律。", "expertConfirm.risk2": "忽略 robots、低間隔（最低 0.05 秒）或高並發（頁面最高 32/資源最高 64）可能導致限流、封禁或法律風險，由使用者自行承擔。作者不提供抓取內容，不鼓勵繞過存取控制或攻擊站點；不提供驗證碼/登入/付費牆/DRM 繞過、代理池/IP 輪換、WAF 對抗或無限並發攻擊。", "expertConfirm.check": "我已閱讀並同意上述風險，僅用於公開可存取或我有權封存的頁面", "expertConfirm.logNote": "確認紀錄只寫入本機日誌，不上傳。", "expertConfirm.ok": "我已理解並啟用",
      "actions.retry": "重試 / 重新打包", "details.assetsSummary": "資源結果：成功 {downloaded}，跳過 {skipped}，失敗 {failed}（單一資源失敗只記日誌，不拖死任務；軟上限只警告）", "details.assetsSkippedList": "跳過清單（{n}）", "details.assetsFailedList": "失敗清單（{n}）", "details.stagingKept": "暫存已保留供排查（查看日誌中的路徑）",
      "hash.localNote": "SHA-256 是本次本機產物指紋（檔案/整包完整性紀錄），不是源站/網路官方校驗值；無需尋找源站雜湊。下方輸入是可選的「自訂預期值/登記值」，不匹配只提示並寫日誌，不刪除產物、不阻塞匯出。", "hash.expectedPlaceholder": "自訂預期值/登記值（SHA-256，選填）", "hash.pass": "通過：與自訂預期值一致", "hash.fail": "不匹配：自訂預期值不同（產物仍保留）",
      "error.expert_mode_required": "此選項需先在設定開啟專家/自負責任模式並完成二次風險確認。", "error.packaging_failed": "本機打包失敗；原始原因在日誌中，可能抓取已成功。可查看日誌後按「重試 / 重新打包」。", "error.path_too_long": "本機路徑/檔名過長；請查看日誌中的暫存路徑並縮短輸出目錄後重試。", "error.permission_denied": "Windows 拒絕存取本機輸出或暫存目錄；請檢查權限/佔用。", "error.disk_full": "本機磁碟剩餘空間不足，無法完成封存。", "error.zip_error": "ZIP 串流寫入或 CRC 校驗失敗；未發布半成品。", "error.out_of_memory": "本機打包時記憶體不足，請降低並發或關閉佔用記憶體的程式。", "error.resource_download_failed": "部分資源下載失敗；任務已繼續，詳情見成功/跳過/失敗清單與日誌。"
    },
    "en-US": {
      "settings.expertMode": "Expert / self-responsibility mode", "settings.enableExpertMode": "Enable expert / self-responsibility mode (second confirmation)",
      "settings.expertModeHint": "Expert mode is wider than full: after a second explicit confirmation it can ignore robots (still off by default), widen path prefix/depth/pages (up to 256 levels / 1,000,000 pages), lower the interval to 0.05s, raise page concurrency to 32 and resource concurrency to 64, and still use external engines/public-page JS rendering. Cross-site resources are references only; no access-control bypass.",
      "settings.expertModeRisk": "Expert mode still never provides CAPTCHA solving, login/paywall/DRM bypass, identity/fingerprint spoofing, proxy pools/IP rotation, WAF evasion, unlimited concurrency/zero-interval attacks or malicious attacks. 403/429/503/WAF/CAPTCHA/login pages only produce a message and backoff.",
      "settings.ignoreRobots": "Ignore robots.txt (expert mode only; off by default; compliance risk is yours)",
      "confirm.fullMode": "Enable full/experimental mode and confirm the risk? You may tune concurrency/interval (minimum 0.1s), external mirroring or public-page browser rendering; full mode still obeys robots by default. To ignore robots, enable the separate expert/self-responsibility mode. High concurrency, short intervals or external engines may violate site terms and trigger rate limits/bans. Crawl only public pages you are entitled to access; no CAPTCHA/login/paywall/DRM bypass; you accept all risk.",
      "expertConfirm.title": "Enable expert / self-responsibility mode", "expertConfirm.risk1": "Crawl only public pages you are entitled to archive; you must confirm the target site's terms, robots, copyright and local law yourself.", "expertConfirm.risk2": "Ignoring robots, short intervals (down to 0.05s) or high concurrency (up to 32 pages/64 resources) may cause rate limits, bans or legal risk, which you accept entirely. The author provides no scraped content and does not encourage bypassing access controls or attacking sites. No CAPTCHA/login/paywall/DRM bypass, proxy pools/IP rotation, WAF evasion or unlimited-concurrency malicious attacks are provided.", "expertConfirm.check": "I have read and accept these risks and will use it only for public pages or pages I am entitled to archive", "expertConfirm.logNote": "The confirmation is recorded only in the local log and is never uploaded.", "expertConfirm.ok": "I understand and enable",
      "actions.retry": "Retry / repackage", "details.assetsSummary": "Resources: {downloaded} downloaded, {skipped} skipped, {failed} failed (single-resource failures are logged and do not kill the task; soft thresholds warn only)", "details.assetsSkippedList": "Skipped list ({n})", "details.assetsFailedList": "Failed list ({n})", "details.stagingKept": "Staging retained for diagnosis (see path in log)",
      "hash.localNote": "SHA-256 is a fingerprint of files produced by this local run (integrity record), not a source-site/online official checksum; no source hash lookup is needed. The optional input below is a custom expected/registered value: a mismatch only warns and is logged, never deletes output or blocks export.", "hash.expectedPlaceholder": "Custom expected/registered SHA-256 (optional)", "hash.pass": "Match: agrees with the custom expected value", "hash.fail": "Mismatch: custom expected value differs (output retained)",
      "error.expert_mode_required": "Enable expert/self-responsibility mode and complete its second risk confirmation in Settings first.", "error.packaging_failed": "Local packaging failed; the raw reason is in the log and the crawl itself may have succeeded. View the log, then Retry / repackage.", "error.path_too_long": "A local path/filename is too long. Check the staging path in the log and shorten the output folder, then retry.", "error.permission_denied": "Windows denied access to the local output or staging folder. Check permissions or files in use.", "error.disk_full": "Not enough free disk space to finish the local archive.", "error.zip_error": "ZIP streaming or CRC verification failed; no incomplete archive was published.", "error.out_of_memory": "The local packager ran out of memory. Lower concurrency or close memory-heavy applications.", "error.resource_download_failed": "Some resources failed to download; the task continued. See the downloaded/skipped/failed lists and log.",
      "about.body": "StaticSiteArchiver v0.9.1 Full Open-Source Edition (local increment)\nMIT License · open source\n\nStandard static mode (default): httpx + protego + trafilatura + lxml, robots, same-origin and 1.5s pacing; removes ads/sidebars/comments; preserves same-origin CSS/images/fonts or clean reader; HTML/TXT/MD/JSON, folder/ZIP, local-artifact SHA-256.\n\nFull/experimental mode requires risk confirmation: external wget/HTTrack mirror, local Edge/Chrome headless public-page rendering, tuned concurrency/interval (minimum 0.1s); robots still obeyed by default.\n\nExpert/self-responsibility mode (off by default, second confirmation): may ignore robots (off by default), widen path/depth/pages and concurrency (interval down to 0.05s, page concurrency up to 32, resource concurrency up to 64). No CAPTCHA/login/paywall/DRM bypass, proxy pools/IP rotation, WAF evasion or unlimited-concurrency attacks; public/authorized pages only; all risk is yours.\n\nAll SHA-256 values identify this local output only, not authoritative source-site hashes; custom expected values are for registration/comparison only. See LICENSE, DISCLAIMER.md, README and CHANGELOG.",
      "help.body": "1. Pre-scan first and confirm before creating a task. Standard mode obeys robots, same-origin and 1.5s pacing (page concurrency 1, resource concurrency 4). Resource count/size thresholds are soft warnings only; a single resource failure is logged and skipped while the task continues. Completion details/logs show downloaded/skipped/failed lists.\n2. Complete offline styling keeps same-origin CSS, images and fonts locally as far as possible, while removing ads/recommendations/comments/navigation/share/scripts/iframes/forms. ZIP streams one member at a time and uses ZIP_STORED for already-compressed assets; folder mode is also supported. Handles are closed after writes.\n3. Enable full/experimental mode in Settings after confirmation to use external wget/HTTrack, Edge/Chrome headless rendering and lower interval/higher concurrency (minimum 0.1s; robots still obeyed by default).\n4. Expert/self-responsibility mode is off by default and requires the second confirm dialog. It may widen depth/pages/path-prefix, raise concurrency (up to 32/64), lower interval to 0.05s and ignore robots (still disabled by default). Choices are logged locally only; it can be turned off at any time. 403/429/503/WAF/CAPTCHA/login only prompt and back off; nothing is bypassed.\n5. SHA-256 is a local-artifact fingerprint. View/copy per-file and whole-package hashes after completion; optionally enter a custom expected value. A mismatch only warns and logs, never deletes output. No online/source hash lookup is required or performed.\n6. Local packaging failures are not mislabeled as network errors. Classified reasons (long path/permissions/disk/ZIP/etc.) plus View log and Retry/repackage are available."
    },
    "ja-JP": {
      "settings.expertMode": "エキスパート / 自己責任モード", "settings.enableExpertMode": "エキスパート / 自己責任モードを有効化（二重確認）",
      "settings.expertModeHint": "エキスパートはフルより広範です。二重確認後、robots を無視（既定は無効）、パス接頭辞/深さ/ページ数（最大 256 階層/1,000,000 ページ）、間隔 0.05 秒、ページ並列 32・リソース並列 64 まで拡張可能。外部エンジン/公開ページ JS レンダリングも利用可能。クロスサイト資源は参照のみで、アクセス制御は回避しません。",
      "settings.expertModeRisk": "エキスパートでも CAPTCHA 破解、ログイン/ペイウォール/DRM 回避、身元/指紋偽装、プロキシプール/IP ローテーション、WAF 回避、無限並列/0 秒間隔攻撃、悪意ある攻撃は提供しません。403/429/503/WAF/CAPTCHA/ログインページは通知とバックオフのみです。",
      "settings.ignoreRobots": "robots.txt を無視（エキスパートモードのみ、既定オフ、コンプライアンス責任は利用者）",
      "expertConfirm.title": "エキスパート / 自己責任モードを有効にする", "expertConfirm.check": "上記リスクを読み、公開アクセス可能またはアーカイブ権限のあるページにのみ使用することに同意します", "expertConfirm.logNote": "確認記録はローカルログのみに保存され、アップロードされません。", "expertConfirm.ok": "理解して有効化",
      "actions.retry": "再試行 / 再パッケージ", "details.assetsSummary": "リソース結果：成功 {downloaded}、スキップ {skipped}、失敗 {failed}（単一リソースの失敗はログのみでタスクを停止しません。ソフト上限は警告のみ）", "details.assetsSkippedList": "スキップ一覧（{n}）", "details.assetsFailedList": "失敗一覧（{n}）", "details.stagingKept": "調査用のステージングを保持（ログのパスを確認）",
      "hash.localNote": "SHA-256 は今回のローカル生成物（ファイル/パッケージ）の完整性記録であり、配信元/オンラインの公式値ではありません。配信元ハッシュの検索は不要です。下の任意入力は「カスタム期待値/登録値」で、不一致は警告とログのみ、成果物を削除せずエクスポートも阻害しません。", "hash.expectedPlaceholder": "カスタム期待値/登録値（SHA-256、任意）", "hash.pass": "一致：カスタム期待値と一致", "hash.fail": "不一致：カスタム期待値と異なります（成果物は保持）",
      "error.expert_mode_required": "このオプションは設定でエキスパート/自己責任モードを有効にし二重確認する必要があります。", "error.packaging_failed": "ローカルパッケージに失敗しました。詳細はログにあり、クロール自体は成功している場合もあります。ログを確認後に再試行/再パッケージしてください。", "error.path_too_long": "ローカルパス/ファイル名が長すぎます。ログのステージングパスを確認し、保存先を短くして再試行してください。", "error.permission_denied": "Windows がローカル出力/ステージングへのアクセスを拒否しました。権限や使用中ファイルを確認してください。", "error.disk_full": "ローカルディスクの空き容量が不足しています。", "error.zip_error": "ZIP ストリームまたは CRC 検証に失敗しました。未完成品は公開されていません。", "error.out_of_memory": "パッケージ時のメモリが不足しました。並列数を下げるか他のアプリを閉じてください。", "error.resource_download_failed": "一部リソースのダウンロードに失敗しました。タスクは継続しています。成功/スキップ/失敗一覧とログを確認してください。"
    },
    "ko-KR": {
      "settings.expertMode": "전문가 / 자기 책임 모드", "settings.enableExpertMode": "전문가 / 자기 책임 모드 활성화(이중 확인)",
      "settings.expertModeHint": "전문가는 풀보다 넓습니다. 이중 확인 후 robots 무시(기본 꺼짐), 경로 접두사/깊이/페이지(최대 256단계/1,000,000페이지), 간격 0.05초, 페이지 동시성 32·리소스 동시성 64까지 확장할 수 있습니다. 외부 엔진/공개 페이지 JS 렌더링도 사용 가능합니다. 교차 사이트 리소스는 참조만 하며 접근 제어를 우회하지 않습니다.",
      "settings.expertModeRisk": "전문가 모드도 CAPTCHA 해독, 로그인/유료장벽/DRM 우회, 신원/지문 위조, 프록시 풀/IP 로테이션, WAF 회피, 무한 동시성/0 간격 공격, 악성 공격을 제공하지 않습니다. 403/429/503/WAF/CAPTCHA/로그인 페이지만 안내하고 백오프합니다.",
      "settings.ignoreRobots": "robots.txt 무시(전문가 모드 전용, 기본 꺼짐, 준수 위험은 사용자 부담)",
      "expertConfirm.title": "전문가 / 자기 책임 모드 활성화", "expertConfirm.check": "위 위험을 읽고 공개 접근 가능하거나 보관 권한이 있는 페이지만 사용하는 데 동의합니다", "expertConfirm.logNote": "확인 기록은 로컬 로그에만 기록되며 업로드되지 않습니다.", "expertConfirm.ok": "이해하고 활성화",
      "actions.retry": "다시 시도 / 다시 패키징", "details.assetsSummary": "리소스 결과: 성공 {downloaded}, 건너뜀 {skipped}, 실패 {failed}(단일 리소스 실패는 로그만 남기고 작업을 중단하지 않음; 소프트 상한은 경고만)", "details.assetsSkippedList": "건너뛴 목록({n})", "details.assetsFailedList": "실패 목록({n})", "details.stagingKept": "진단용 스테이징 보관(로그의 경로 확인)",
      "hash.localNote": "SHA-256은 이번 로컬 산출물의 지문(파일/패키지 무결성 기록)이며 소스 사이트/온라인 공식 값이 아닙니다. 소스 해시를 찾을 필요가 없습니다. 아래 선택 입력은 사용자 지정 예상/등록값이며 불일치는 경고와 로그만 남기고 산출물을 삭제하거나 내보내기를 막지 않습니다.", "hash.expectedPlaceholder": "사용자 지정 예상/등록값(SHA-256, 선택)", "hash.pass": "통과: 사용자 지정 예상값과 일치", "hash.fail": "불일치: 사용자 지정 예상값과 다름(산출물 유지)",
      "error.expert_mode_required": "이 옵션은 먼저 설정에서 전문가/자기 책임 모드를 활성화하고 이중 위험 확인을 완료해야 합니다.", "error.packaging_failed": "로컬 패키징에 실패했습니다. 자세한 원인은 로그에 있으며 크롤링은 성공했을 수 있습니다. 로그를 본 뒤 다시 시도/다시 패키징하세요.", "error.path_too_long": "로컬 경로/파일명이 너무 깁니다. 로그의 스테이징 경로를 확인하고 출력 폴더를 줄인 뒤 다시 시도하세요.", "error.permission_denied": "Windows가 로컬 출력/스테이징 폴더 접근을 거부했습니다. 권한이나 사용 중인 파일을 확인하세요.", "error.disk_full": "로컬 디스크 여유 공간이 부족합니다.", "error.zip_error": "ZIP 스트림 또는 CRC 검증 실패. 미완성 산출물은 게시되지 않았습니다.", "error.out_of_memory": "패키징 중 메모리가 부족합니다. 동시성을 낮추거나 메모리를 많이 쓰는 앱을 닫으세요.", "error.resource_download_failed": "일부 리소스 다운로드 실패. 작업은 계속되었습니다. 성공/건너뜀/실패 목록과 로그를 확인하세요."
    },
    "fr-FR": {
      "settings.expertMode": "Mode expert / responsabilité de l’utilisateur", "settings.enableExpertMode": "Activer le mode expert / responsabilité de l’utilisateur (double confirmation)",
      "settings.expertModeHint": "Le mode expert est plus large que le mode complet : après une seconde confirmation explicite, il peut ignorer robots (toujours désactivé par défaut), élargir le préfixe/la profondeur/les pages (jusqu’à 256 niveaux / 1 000 000 pages), réduire l’intervalle à 0,05 s et monter la concurrence à 32 pages / 64 ressources, avec moteurs externes/rendu JS de pages publiques. Les ressources inter-sites restent des références ; aucun contournement d’accès.",
      "settings.expertModeRisk": "Le mode expert ne fournit toujours pas : résolution de CAPTCHA, contournement connexion/paywall/DRM, usurpation d’identité/empreinte, pools de proxies/rotation d’IP, contournement WAF, concurrence illimitée/intervalle zéro, attaques malveillantes. Les pages 403/429/503/WAF/CAPTCHA/connexion affichent seulement un message et un backoff.",
      "settings.ignoreRobots": "Ignorer robots.txt (mode expert uniquement ; désactivé par défaut ; risque de conformité à votre charge)",
      "expertConfirm.title": "Activer le mode expert / responsabilité de l’utilisateur", "expertConfirm.check": "J’ai lu et accepté ces risques et n’utiliserai le mode que pour des pages publiques ou que j’ai le droit d’archiver", "expertConfirm.logNote": "La confirmation est enregistrée uniquement dans le journal local, jamais envoyée.", "expertConfirm.ok": "Je comprends et j’active",
      "actions.retry": "Réessayer / rempaqueter", "details.assetsSummary": "Ressources : {downloaded} téléchargées, {skipped} ignorées, {failed} échouées (un échec unitaire est journalisé sans arrêter la tâche ; les seuils souples ne sont que des avertissements)", "details.assetsSkippedList": "Liste ignorée ({n})", "details.assetsFailedList": "Liste des échecs ({n})", "details.stagingKept": "Espace de travail conservé pour diagnostic (voir le chemin dans le journal)",
      "hash.localNote": "SHA-256 est une empreinte des fichiers produits par cette exécution locale (intégrité), pas une somme officielle de la source ni en ligne ; aucune recherche de hash source n’est requise. La saisie ci-dessous est une « valeur attendue/enregistrée personnalisée » facultative ; un écart avertit et journalise seulement, sans supprimer le résultat ni bloquer l’export.", "hash.expectedPlaceholder": "Valeur attendue/enregistrée personnalisée (SHA-256, facultatif)", "hash.pass": "Correspond : identique à la valeur personnalisée", "hash.fail": "Différence : la valeur personnalisée diffère (résultat conservé)",
      "error.expert_mode_required": "Activez d’abord le mode expert/responsabilité de l’utilisateur et sa seconde confirmation dans les réglages.", "error.packaging_failed": "Le paquetage local a échoué ; la cause brute est dans le journal et l’exploration peut avoir réussi. Consultez le journal puis Réessayer / rempaqueter.", "error.path_too_long": "Un chemin/nom de fichier local est trop long. Vérifiez le chemin de travail dans le journal et raccourcissez le dossier de sortie.", "error.permission_denied": "Windows a refusé l’accès au dossier de sortie/travail local. Vérifiez les permissions ou les fichiers utilisés.", "error.disk_full": "Espace disque local insuffisant pour terminer l’archive.", "error.zip_error": "Échec du flux ZIP ou de la vérification CRC ; aucune archive incomplète n’a été publiée.", "error.out_of_memory": "Mémoire insuffisante lors du paquetage. Réduisez la concurrence ou fermez des applications gourmandes.", "error.resource_download_failed": "Certaines ressources n’ont pas pu être téléchargées ; la tâche a continué. Voir les listes et le journal."
    },
    "de-DE": {
      "settings.expertMode": "Experten- / Eigenverantwortungsmodus", "settings.enableExpertMode": "Experten- / Eigenverantwortungsmodus aktivieren (zweite Bestätigung)",
      "settings.expertModeHint": "Der Expertenmodus ist weiter als der Vollmodus: Nach ausdrücklicher zweiter Bestätigung darf er robots ignorieren (standardmäßig weiter aus), Pfadpräfix/Tiefe/Seiten erweitern (bis 256 Ebenen/1.000.000 Seiten), Intervall auf 0,05 s senken und Parallelität auf 32 Seiten/64 Ressourcen erhöhen; externe Engines/JS-Rendering öffentlicher Seiten bleiben verfügbar. Websiteübergreifende Ressourcen sind nur Referenzen, keine Zugriffsumgehung.",
      "settings.expertModeRisk": "Auch der Expertenmodus bietet nie CAPTCHA-Lösung, Login/Paywall/DRM-Umgehung, Identitäts-/Fingerprint-Spoofing, Proxy-Pools/IP-Rotation, WAF-Umgehung, unbegrenzte Parallelität/Null-Intervall-Angriffe oder bösartige Angriffe. 403/429/503/WAF/CAPTCHA/Login-Seiten erzeugen nur Hinweis und Backoff.",
      "settings.ignoreRobots": "robots.txt ignorieren (nur Expertenmodus; standardmäßig aus; Compliance-Risiko bei Ihnen)",
      "expertConfirm.title": "Experten- / Eigenverantwortungsmodus aktivieren", "expertConfirm.check": "Ich habe die Risiken gelesen und nutze ihn nur für öffentliche oder von mir berechtigt archivierte Seiten", "expertConfirm.logNote": "Die Bestätigung wird nur im lokalen Protokoll gespeichert und nie hochgeladen.", "expertConfirm.ok": "Verstanden und aktivieren",
      "actions.retry": "Erneut versuchen / neu verpacken", "details.assetsSummary": "Ressourcen: {downloaded} geladen, {skipped} übersprungen, {failed} fehlgeschlagen (Einzelfehler werden protokolliert und stoppen die Aufgabe nicht; weiche Schwellen warnen nur)", "details.assetsSkippedList": "Übersprungene Liste ({n})", "details.assetsFailedList": "Fehlerliste ({n})", "details.stagingKept": "Bereitstellung für Diagnose behalten (Pfad im Protokoll)",
      "hash.localNote": "SHA-256 ist ein Fingerabdruck der in diesem lokalen Lauf erzeugten Dateien (Integritätsnachweis), keine offizielle Quell-/Online-Prüfsumme; eine Quellhash-Suche ist nicht nötig. Die optionale Eingabe unten ist ein benutzerdefinierter Erwartungs-/Registrierwert: Abweichungen warnen und protokollieren nur, löschen keine Ausgabe und blockieren den Export nicht.", "hash.expectedPlaceholder": "Benutzerdefinierter Erwartungs-/Registrierwert (SHA-256, optional)", "hash.pass": "Passt: stimmt mit dem benutzerdefinierten Wert überein", "hash.fail": "Abweichung: benutzerdefinierter Wert anders (Ausgabe bleibt erhalten)",
      "error.expert_mode_required": "Diese Option erfordert zuerst Experten-/Eigenverantwortungsmodus und dessen zweite Risikobestätigung in den Einstellungen.", "error.packaging_failed": "Lokales Verpacken fehlgeschlagen; die genaue Ursache steht im Protokoll, der Crawl kann erfolgreich gewesen sein. Protokoll prüfen und erneut verpacken.", "error.path_too_long": "Lokaler Pfad/Dateiname zu lang. Bereitstellungspfad im Protokoll prüfen und Ausgabeordner verkürzen.", "error.permission_denied": "Windows verweigerte den Zugriff auf lokalen Ausgabe-/Bereitstellungsordner. Berechtigungen/offene Dateien prüfen.", "error.disk_full": "Nicht genug freier lokaler Speicherplatz für das Archiv.", "error.zip_error": "ZIP-Stream oder CRC-Prüfung fehlgeschlagen; kein unvollständiges Archiv veröffentlicht.", "error.out_of_memory": "Zu wenig Speicher beim lokalen Verpacken. Parallelität senken oder speicherintensive Programme schließen.", "error.resource_download_failed": "Einige Ressourcen konnten nicht geladen werden; die Aufgabe lief weiter. Erfolgs-/Übersprungen-/Fehlerlisten und Protokoll prüfen."
    },
    "es-ES": {
      "settings.expertMode": "Modo experto / responsabilidad del usuario", "settings.enableExpertMode": "Activar modo experto / responsabilidad del usuario (segunda confirmación)",
      "settings.expertModeHint": "El modo experto es más amplio que el completo: tras una segunda confirmación explícita puede ignorar robots (sigue desactivado por defecto), ampliar prefijo/profundidad/páginas (hasta 256 niveles / 1.000.000 páginas), bajar el intervalo a 0,05 s y subir la concurrencia a 32 páginas / 64 recursos, con motores externos/renderizado JS de páginas públicas. Los recursos de otros sitios solo son referencias, sin eludir controles de acceso.",
      "settings.expertModeRisk": "El modo experto tampoco ofrece resolución de CAPTCHA, elusión de inicio de sesión/paywall/DRM, suplantación de identidad/huella, grupos de proxies/rotación de IP, evasión de WAF, concurrencia ilimitada/intervalo cero ni ataques maliciosos. Páginas 403/429/503/WAF/CAPTCHA/inicio de sesión solo muestran aviso y backoff.",
      "settings.ignoreRobots": "Ignorar robots.txt (solo modo experto; desactivado por defecto; riesgo de cumplimiento suyo)",
      "expertConfirm.title": "Activar modo experto / responsabilidad del usuario", "expertConfirm.check": "He leído y acepto estos riesgos y solo lo usaré en páginas públicas o que tenga derecho a archivar", "expertConfirm.logNote": "La confirmación solo se guarda en el registro local y nunca se sube.", "expertConfirm.ok": "Entiendo y activo",
      "actions.retry": "Reintentar / reempaquetar", "details.assetsSummary": "Recursos: {downloaded} descargados, {skipped} omitidos, {failed} fallidos (un fallo individual se registra y no detiene la tarea; los umbrales suaves solo avisan)", "details.assetsSkippedList": "Lista omitida ({n})", "details.assetsFailedList": "Lista de fallos ({n})", "details.stagingKept": "Se conserva el espacio de trabajo para diagnóstico (ver ruta en el registro)",
      "hash.localNote": "SHA-256 es una huella de los archivos producidos por esta ejecución local (integridad), no una suma oficial del sitio fuente ni en línea; no hace falta buscar hashes de origen. La entrada inferior es un valor esperado/registrado personalizado opcional: una diferencia solo avisa y registra, sin borrar el resultado ni bloquear la exportación.", "hash.expectedPlaceholder": "Valor esperado/registrado personalizado (SHA-256, opcional)", "hash.pass": "Coincide: igual al valor personalizado", "hash.fail": "No coincide: el valor personalizado es diferente (resultado conservado)",
      "error.expert_mode_required": "Active primero el modo experto/responsabilidad del usuario y su segunda confirmación en Ajustes.", "error.packaging_failed": "Falló el empaquetado local; la causa está en el registro y el rastreo pudo haber tenido éxito. Revise el registro y pulse Reintentar / reempaquetar.", "error.path_too_long": "Una ruta/nombre local es demasiado largo. Revise la ruta de trabajo en el registro y acorte la carpeta de salida.", "error.permission_denied": "Windows denegó el acceso a la carpeta local de salida/trabajo. Revise permisos o archivos en uso.", "error.disk_full": "No hay suficiente espacio libre local para terminar el archivo.", "error.zip_error": "Falló el flujo ZIP o la verificación CRC; no se publicó un archivo incompleto.", "error.out_of_memory": "Falta memoria al empaquetar localmente. Reduzca la concurrencia o cierre aplicaciones que consuman memoria.", "error.resource_download_failed": "Algunos recursos fallaron al descargarse; la tarea continuó. Vea las listas y el registro."
    },
    "ru-RU": {
      "settings.expertMode": "Экспертный / режим личной ответственности", "settings.enableExpertMode": "Включить экспертный / режим личной ответственности (второе подтверждение)",
      "settings.expertModeHint": "Экспертный режим шире полного: после второго явного подтверждения можно игнорировать robots (по-прежнему выкл. по умолчанию), расширить префикс/глубину/страницы (до 256 уровней / 1 000 000 страниц), снизить интервал до 0,05 с и поднять параллельность до 32 страниц / 64 ресурсов, сохраняя внешние движки/JS-рендеринг публичных страниц. Межсайтовые ресурсы — только ссылки, без обхода контроля доступа.",
      "settings.expertModeRisk": "Экспертный режим также не предоставляет решение CAPTCHA, обход входа/платного доступа/DRM, подделку личности/отпечатка, пулы прокси/ротацию IP, обход WAF, неограниченную параллельность/атаки с нулевым интервалом или вредоносные атаки. Страницы 403/429/503/WAF/CAPTCHA/входа лишь показывают сообщение и включают backoff.",
      "settings.ignoreRobots": "Игнорировать robots.txt (только экспертный режим; по умолчанию выкл.; ответственность за соблюдение на вас)",
      "expertConfirm.title": "Включить экспертный / режим личной ответственности", "expertConfirm.check": "Я прочитал(а) и принимаю эти риски и буду использовать только публичные страницы или страницы, которые имею право архивировать", "expertConfirm.logNote": "Подтверждение записывается только в локальный журнал и не загружается.", "expertConfirm.ok": "Понимаю и включаю",
      "actions.retry": "Повторить / перепаковать", "details.assetsSummary": "Ресурсы: {downloaded} загружено, {skipped} пропущено, {failed} с ошибкой (сбой одного ресурса пишется в журнал и не останавливает задачу; мягкие пороги только предупреждают)", "details.assetsSkippedList": "Пропущенный список ({n})", "details.assetsFailedList": "Список ошибок ({n})", "details.stagingKept": "Временная папка сохранена для диагностики (см. путь в журнале)",
      "hash.localNote": "SHA-256 — отпечаток файлов, созданных этим локальным запуском (запись целостности), а не официальная контрольная сумма исходного сайта/сети; искать исходный хеш не требуется. Поле ниже — необязательное пользовательское ожидаемое/регистрируемое значение: несовпадение только предупреждает и пишется в журнал, не удаляет результат и не блокирует экспорт.", "hash.expectedPlaceholder": "Пользовательское ожидаемое/регистрируемое значение (SHA-256, необязательно)", "hash.pass": "Совпадает: равно пользовательскому ожидаемому значению", "hash.fail": "Не совпадает: пользовательское значение отличается (результат сохранён)",
      "error.expert_mode_required": "Сначала включите экспертный/режим личной ответственности и пройдите второе подтверждение риска в настройках.", "error.packaging_failed": "Локальная упаковка не удалась; причина в журнале, сам обход мог завершиться успешно. Откройте журнал и нажмите «Повторить / перепаковать».", "error.path_too_long": "Локальный путь/имя файла слишком длинное. Проверьте временный путь в журнале и сократите папку вывода.", "error.permission_denied": "Windows отказал в доступе к локальной папке вывода/временной папке. Проверьте права или занятые файлы.", "error.disk_full": "На локальном диске недостаточно места для архива.", "error.zip_error": "Ошибка ZIP-потока или проверки CRC; незавершённый архив не опубликован.", "error.out_of_memory": "Недостаточно памяти при локальной упаковке. Снизьте параллельность или закройте ресурсоёмкие приложения.", "error.resource_download_failed": "Некоторые ресурсы не загрузились; задача продолжилась. См. списки загруженных/пропущенных/ошибочных и журнал."
    }
  };
  Object.keys(V071).forEach(function (code) {
    window.I18N[code] = Object.assign({}, window.I18N[code] || {}, V071[code]);
  });
})();

/* v0.9.0: merged full mode, three-step expert confirmation, local repackage/resume. */
(function () {
  var V080 = {
    "zh-CN": {
      "settings.enableExpertMode": "启用专家 / 自担责任模式（需三次确认）",
      "settings.fullModeHint": "标准静态模式（默认）：httpx + protego + trafilatura + lxml，遵守 robots、同源与 1.5 秒基准限速；去广告/侧栏/评论，保留同源样式或纯净阅读，HTML/TXT/MD/JSON，文件夹/ZIP，本地 SHA-256。",
      "settings.expertModeHint": "专家模式为高风险公开网页离线归档增强：在满血常规能力之上，可忽略 robots（默认关，单独勾选）、更高可控并发/更低间隔（间隔最低 0.02 秒、页面并发最高 64、资源并发最高 128、深度最高 512、页数最高 2,000,000），并允许用户明确输入的公开网页、自有私网/本地单一页面目标；不做网段/端口扫描、批量探测。仍禁止验证码/登录/付费墙/DRM 绕过、代理池/IP 轮换、WAF 对抗、DDoS、无限并发/0 间隔轰炸、窃取隐私或非公开数据。",
      "settings.expertModeRisk": "专家模式只定位为高风险公开网页离线归档增强，不用于攻击/DDoS/窃取/破解。无法逐站判断内容历史收费状态、版权归属或站点条款；抓取内容版权归原站点/作者所有。三次确认并自担全部责任；软件与作者不承担使用产生的责任，不保证用户行为合法，不构成法律建议。",
      "confirm.fullMode": "启用满血/实验模式（只需一次确认）？可调并发/间隔（最低 0.05 秒、页面并发最高 32、资源并发最高 64）、外部 wget/HTTrack 镜像或公开页 Edge/Chrome headless 渲染、放宽路径前缀/深度最高 256/页数最高 1,000,000、抓取更多同源资源。默认仍遵守 robots；忽略 robots 仅在专家模式三次确认后单独勾选。高并发/低间隔/外部引擎可能违反站点条款并触发限流/封禁；请只抓取你有权访问的公开页面，不绕过验证码/登录/付费墙/DRM。",
      "confirm.disableExpert": "确认关闭专家 / 自担责任模式？将同时关闭“忽略 robots”，并恢复满血/标准边界；本机日志会记录本次确认。",
      "confirm.enableIgnoreRobots": "确认在专家模式中单独开启“忽略 robots.txt”？仅用于你有权归档的公开/自有目标；可能违反站点条款、版权或当地法律，限流/封禁/法律风险由你自行承担。",
      "confirm.disableIgnoreRobots": "确认关闭“忽略 robots.txt”？将恢复遵守 robots.txt。",
      "expertConfirm.step1": "第 1 次确认 · 高风险警告：专家模式可能违反目标站条款、robots、版权或当地法律，可能导致限流、封禁或被追责。它只用于高风险公开网页离线归档增强，不用于攻击、DDoS、窃取、破解或绕过访问控制。",
      "expertConfirm.step2": "第 2 次确认：请确认你已了解法律、站点条款、版权与封禁风险；仅抓取用户明确输入的公开网页或自己有权归档的页面；全部后果由你自行承担。",
      "expertConfirm.step3": "第 3 次确认（升级）：必须勾选下列声明后才能启用专家模式。",
      "expertConfirm.exactConsent": "我自行承担全部责任与风险，包括可能违反站点条款、robots、版权及当地法律；软件提供者与软件本身不承担任何责任",
      "expertConfirm.continue": "仍要继续", "expertConfirm.acknowledge": "我已知晓", "expertConfirm.ok": "确认并启用",
      "actions.repackage": "仅从暂存重新打包（不联网）", "toast.repackageQueued": "已安排仅从本地暂存重新打包",
      "error.resume_cache_incomplete": "本地暂存不完整，无法续传或仅从暂存重新打包；只能重新开始。",
      "about.body": "StaticSiteArchiver v0.9.1 满血开源版\nMIT License · 开源软件\n\n标准静态模式（默认）：httpx + protego + trafilatura + lxml，遵守 robots、同源与 1.5 秒基准限速；去广告/侧栏/评论，保留同源 CSS/图片/字体或纯净阅读，HTML/TXT/MD/JSON、文件夹/ZIP、本地产物 SHA-256。\n\n满血/实验模式（一次确认，默认关闭）：可调并发/间隔（最低 0.05 秒、页面并发最高 32、资源并发最高 64）、外部 wget/HTTrack、本机 Edge/Chrome headless 公开页渲染、放宽路径/深度最高 256/页数最高 1,000,000；仍默认遵守 robots。\n\n专家/自担责任模式（默认关闭，三次确认）：高风险公开网页离线归档增强；可单独忽略 robots（默认关）、更高可控并发/更低间隔（最低 0.02 秒、页面并发最高 64、资源并发最高 128、深度最高 512、页数最高 2,000,000），允许用户明确输入的公开网页/自有私网本地单一页面目标；不用于攻击/DDoS/窃取/破解，禁止验证码/登录/付费墙/DRM 绕过、代理池/IP 轮换、WAF 对抗、无限并发/0 间隔、网段/端口扫描。软件与作者不承担使用产生的责任，不保证行为合法，不构成法律建议。\n\n支持边抓边存分桶、断点续抓（只补未完成/失败/缺失）、仅从本地暂存重新打包、尽量全量打包软上限、长路径/ZIP 流式与本地 SHA-256 指纹。详见 LICENSE、DISCLAIMER、README。",
      "help.body": "1. 新建任务先预扫描；确认后创建并开始。标准模式默认遵守 robots、同源、1.5 秒限速。资源数量/大小仅软警告不拦，单资源失败记录并继续；完成后显示成功/跳过/失败清单。\n2. 满血/实验模式默认关闭，开启只需一次确认：可调并发/间隔（最低 0.05 秒、页面并发最高 32、资源并发最高 64）、外部 wget/HTTrack 镜像、本机 Edge/Chrome headless 公开页渲染、放宽路径前缀/深度最高 256/页数最高 1,000,000；默认仍遵守 robots。\n3. 专家/自担责任模式默认关闭，点击后必须连续通过三次弹窗：第1次红色警告点“仍要继续”，第2次点“我已知晓”，第3次必须勾选完整责任声明才能确认。启用后“忽略 robots”才可点击，且默认仍是关闭；用户单独点击并再次确认后才真正忽略 robots。关闭专家模式或忽略 robots 也需要确认，确认记录只写本机日志，不上传。\n4. 专家模式只定位为高风险公开网页离线归档增强：可更高可控并发/更低间隔（最低 0.02 秒、页面并发最高 64、资源并发最高 128、深度最高 512、页数最高 2,000,000），允许用户明确输入的公开网页或自有私网/本地单一页面目标（不做网段/端口扫描/批量探测）。禁止也绝不实现：DDoS/DoS、无限并发/0间隔、代理池/IP轮换、WAF对抗、验证码破解、登录态复制、付费墙/DRM绕过、窃取隐私/非公开数据、破坏或越权。工具仅抓取用户输入网页的内容。\n5. 抓取时按页面/CSS/图片/字体分桶立即落盘并更新清单；暂停后继续不重抓已完成；停止/退出后再次开始或失败重试只补未完成/失败/缺失 URL，再次扫描新链接会追加候选；暂存不完整会明确提示只能重新开始。\n6. 任务详情/右键“仅从暂存重新打包（不联网）”只读本地暂存组装完整离线归档，不联网全量扫描；最终文件夹/ZIP 的 HTML/CSS/图片引用保持正确。单个资源缺失可降级并保留清单/提示，不会丢弃其他成功资源。\n7. SHA-256 是本次本地产物指纹（文件夹另写 checksums.sha256/manifest.json），不是源站官方校验值；可自定义预期值比对，不一致只提示并写日志，不删产物、不阻塞导出。"
    },
    "zh-TW": {
      "settings.enableExpertMode": "啟用專家 / 自負責任模式（需三次確認）",
      "settings.expertModeHint": "專家模式為高風險公開網頁離線封存增強：在滿血常規能力之上，可忽略 robots（預設關，單獨勾選）、更高可控並發/更低間隔（間隔最低 0.02 秒、頁面並發最高 64、資源並發最高 128、深度最高 512、頁數最高 2,000,000），並允許使用者明確輸入的公開網頁、自有私網/本地單一頁面目標；不做網段/埠掃描、批量探測。仍禁止驗證碼/登入/付費牆/DRM 繞過、代理池/IP 輪換、WAF 對抗、DDoS、無限並發/0 間隔、竊取隱私或非公開資料。",
      "settings.expertModeRisk": "專家模式只定位為高風險公開網頁離線封存增強，不用於攻擊/DDoS/竊取/破解。無法逐站判斷內容歷史收費狀態、著作權歸屬或站點條款；內容著作權歸原站點/作者所有。三次確認並自負全部責任；軟體與作者不承擔使用產生的責任，不保證行為合法，不構成法律建議。",
      "confirm.fullMode": "啟用滿血/實驗模式（只需一次確認）？可調並發/間隔（最低 0.05 秒、頁面並發最高 32、資源並發最高 64）、外部 wget/HTTrack 或公開頁 Edge/Chrome headless 渲染、放寬路徑前綴/深度最高 256/頁數最高 1,000,000；仍預設遵守 robots，忽略 robots 僅在專家模式三次確認後單獨勾選。請只抓取你有權存取之公開頁面，不繞過驗證碼/登入/付費牆/DRM。",
      "confirm.disableExpert": "確認關閉專家 / 自負責任模式？將同時關閉「忽略 robots」並恢復滿血/標準邊界；本機日誌會記錄。",
      "confirm.enableIgnoreRobots": "確認在專家模式中單獨開啟「忽略 robots.txt」？僅用於你有權封存的公開/自有目標；合規、限流/封禁/法律風險由你自負。",
      "confirm.disableIgnoreRobots": "確認關閉「忽略 robots.txt」？將恢復遵守 robots.txt。",
      "expertConfirm.step1": "第 1 次確認 · 高風險警告：專家模式可能違反目標站條款、robots、著作權或當地法律，可能導致限流、封禁或被追責。僅用於高風險公開網頁離線封存增強，不用於攻擊、DDoS、竊取、破解或繞過存取控制。",
      "expertConfirm.step2": "第 2 次確認：請確認你已了解法律、站點條款、著作權與封禁風險；僅抓取使用者明確輸入的公開網頁或自己有權封存的頁面；全部後果自負。",
      "expertConfirm.step3": "第 3 次確認（升級）：必須勾選下列聲明後才能啟用專家模式。",
      "expertConfirm.exactConsent": "我自行承擔全部責任與風險，包括可能違反站點條款、robots、著作權及當地法律；軟體提供者與軟體本身不承擔任何責任",
      "expertConfirm.continue": "仍要繼續", "expertConfirm.acknowledge": "我已知曉", "expertConfirm.ok": "確認並啟用",
      "actions.repackage": "僅從暫存重新打包（不連網）", "toast.repackageQueued": "已安排僅從本機暫存重新打包",
      "error.resume_cache_incomplete": "本機暫存不完整，無法續傳或僅從暫存重新打包；只能重新開始。"
    },
    "en-US": {
      "settings.enableExpertMode": "Enable expert / self-responsibility mode (three confirmations required)",
      "settings.fullModeHint": "Standard static mode (default): httpx + protego + trafilatura + lxml, robots, same-origin and 1.5s pacing; ad/sidebar/comment removal, complete offline styling or clean reader, HTML/TXT/MD/JSON, folder/ZIP and local SHA-256 fingerprints.",
      "settings.expertModeHint": "Expert mode is a high-risk public-web offline archiving enhancement: beyond full-mode abilities it can ignore robots (off by default, separately ticked), raise controllable concurrency/lower interval (minimum 0.02s, page concurrency up to 64, resource concurrency up to 128, depth up to 512, pages up to 2,000,000) and permit an explicitly user-entered public page or the user's own private/local single-page target; no network/port scanning or bulk probing. Still forbidden: CAPTCHA/login/paywall/DRM bypass, proxy pools/IP rotation, WAF evasion, DDoS, unlimited concurrency/zero-interval flooding, stalking private data or non-public data.",
      "settings.expertModeRisk": "Expert mode is only a high-risk public-web offline archiving enhancement, not for attacks/DDoS/theft/cracking. The tool cannot determine per-site historical paywall status, copyright ownership or terms; scraped content remains the site/author's property. Three confirmations and full self-responsibility; software/author accept no liability from use, do not guarantee legality and do not give legal advice.",
      "confirm.fullMode": "Enable full/experimental mode (one confirmation)? Tune concurrency/interval (minimum 0.05s, page concurrency up to 32, resource concurrency up to 64), external wget/HTTrack mirroring or public-page Edge/Chrome headless rendering, wider path prefix/depth up to 256/pages up to 1,000,000, and more same-origin resources. Robots is still obeyed by default; ignoring robots requires expert mode's three confirmations and a separate tick. High concurrency/low interval/external engines may violate site terms and cause rate limits/bans; crawl only public pages you are entitled to access and never bypass CAPTCHA/login/paywall/DRM.",
      "confirm.disableExpert": "Disable expert/self-responsibility mode? This also turns off Ignore robots and restores full/standard boundaries; the local log records the confirmation.",
      "confirm.enableIgnoreRobots": "Separately enable Ignore robots.txt in expert mode? Use only on public/owned targets you are entitled to archive; compliance, rate-limit/ban/legal risk is yours.",
      "confirm.disableIgnoreRobots": "Disable Ignore robots.txt and return to obeying robots.txt?",
      "expertConfirm.step1": "Confirmation 1 · HIGH-RISK WARNING: expert mode may violate target terms, robots, copyright or local law, and may cause rate limits, bans or liability. It is only a high-risk public-web offline archiving enhancement, not for attacks, DDoS, theft, cracking or bypassing access controls.",
      "expertConfirm.step2": "Confirmation 2: confirm that you understand legal, terms, copyright and ban risks; crawl only explicitly entered public pages or pages you are entitled to archive; you accept all consequences.",
      "expertConfirm.step3": "Confirmation 3 (escalated): you must tick the responsibility statement below before expert mode can be enabled.",
      "expertConfirm.exactConsent": "I accept full responsibility and risk, including possible violations of site terms, robots, copyright and local law; the software provider and the software accept no liability",
      "expertConfirm.continue": "Continue anyway", "expertConfirm.acknowledge": "I understand", "expertConfirm.ok": "Confirm and enable",
      "actions.repackage": "Repackage from local staging only (offline)", "actions.replenish": "Replenish resources/missing only (no page re-crawl)", "toast.replenishQueued": "Resource-only replenish queued; completed pages are not re-crawled", "toast.repackageQueued": "Offline local repackage queued",
      "error.resume_cache_incomplete": "Local staging is incomplete; resume or offline repackage is impossible. Only a fresh restart is allowed.",
      "about.body": "StaticSiteArchiver v0.9.1 Full Open-Source Edition\nMIT License · open source\n\nStandard static mode (default): httpx + protego + trafilatura + lxml, robots, same-origin and 1.5s pacing; ad/sidebar/comment removal; complete offline styling or clean reader; HTML/TXT/MD/JSON, folder/ZIP and local SHA-256 fingerprints.\n\nFull/experimental mode (one confirmation, off by default): tuned concurrency/interval (minimum 0.05s, page concurrency up to 32, resource concurrency up to 64), external wget/HTTrack, local Edge/Chrome headless public-page rendering, wider path/depth up to 256/pages up to 1,000,000; robots still obeyed by default.\n\nExpert/self-responsibility mode (off by default, three confirmations): high-risk public-web offline archiving enhancement; separately ignore robots (off by default), higher controllable concurrency/lower interval (minimum 0.02s, page concurrency up to 64, resource concurrency up to 128, depth up to 512, pages up to 2,000,000), and explicitly entered public pages or the user's own private/local single-page target. Not for attacks/DDoS/theft/cracking; CAPTCHA/login/paywall/DRM bypass, proxy pools/IP rotation, WAF evasion, unlimited concurrency/zero-interval flooding and network/port scanning are forbidden. Software/author accept no liability, do not guarantee legality and give no legal advice.\n\nSupports edge-write buckets, resumable fetch (only unfinished/failed/missing), offline repackage from local staging, soft-limit full packing, long-path/ZIP streaming and local SHA-256 fingerprints. See LICENSE, DISCLAIMER and README.",
      "help.body": "1. Pre-scan first, then confirm and start. Standard mode obeys robots, same-origin and 1.5s pacing. Resource count/size thresholds are soft warnings; a single failure is logged and skipped; completion shows downloaded/skipped/failed lists.\n2. Full/experimental mode is off by default and needs one confirmation: tune concurrency/interval (minimum 0.05s, page concurrency up to 32, resource concurrency up to 64), external wget/HTTrack, local Edge/Chrome headless rendering, wider path prefix/depth up to 256/pages up to 1,000,000; robots still obeyed by default.\n3. Expert/self-responsibility mode is off by default. Enabling it requires three consecutive dialogs: red warning → Continue anyway; second warning → I understand; third escalated dialog → tick the full responsibility statement before Confirm and enable. Only then Ignore robots becomes clickable, and it is still off by default; the user must separately tick and confirm it. Disabling expert mode or Ignore robots also requires confirmation; confirmations are logged locally only.\n4. Expert mode is only a high-risk public-web offline archiving enhancement: higher controllable concurrency/lower interval (minimum 0.02s, page concurrency up to 64, resource concurrency up to 128, depth up to 512, pages up to 2,000,000), and explicitly entered public pages or the user's own private/local single-page target (no network/port scanning or bulk probing). It never implements DDoS/DoS, unlimited concurrency/zero interval, proxy pools/IP rotation, WAF evasion, CAPTCHA cracking, login-state copying, paywall/DRM bypass, private/non-public data theft or unauthorized damage. The tool only fetches user-entered page content.\n5. Pages/CSS/images/fonts are written to buckets immediately with an updated manifest; pause/resume never refetches completed URLs; stop/exit then start/retry only fills unfinished/failed/missing URLs and adds newly found links; incomplete staging explicitly forces a fresh restart.\n6. Task details/context menu Repackage from local staging only (offline) reads local staging and assembles a complete archive without network crawling; final folder/ZIP keeps HTML/CSS/image references consistent. Missing resources degrade with a list and never drop other successful assets.\n7. SHA-256 is a local-artifact fingerprint (folder also writes checksums.sha256/manifest.json), not an official source-site hash; custom expected values only warn/log on mismatch and never delete output or block export."
    }
  };
  Object.keys(V080).forEach(function (code) {
    window.I18N[code] = Object.assign({}, window.I18N[code] || {}, V080[code]);
  });
})();

/* For locales whose full UI translation follows later, refresh the changed
   v0.8 high-risk/expert/resume strings with the complete English text so old
   single-confirmation wording can never remain visible. */
(function () {
  var en = window.I18N["en-US"];
  var keys = [
    "settings.enableExpertMode", "settings.fullModeHint", "settings.expertModeHint", "settings.expertModeRisk",
    "confirm.fullMode", "confirm.disableExpert", "confirm.enableIgnoreRobots", "confirm.disableIgnoreRobots",
    "expertConfirm.step1", "expertConfirm.step2", "expertConfirm.step3", "expertConfirm.exactConsent",
    "expertConfirm.continue", "expertConfirm.acknowledge", "expertConfirm.ok", "actions.repackage",
    "toast.repackageQueued", "error.resume_cache_incomplete", "about.body", "help.body"
  ];
  ["ja-JP", "ko-KR", "fr-FR", "de-DE", "es-ES", "ru-RU"].forEach(function (code) {
    var patch = {};
    keys.forEach(function (key) { patch[key] = en[key]; });
    window.I18N[code] = Object.assign({}, window.I18N[code] || {}, patch);
  });
})();

/* v0.9.0: host-directory mirror mode, integrity report and link discovery details. */
(function () {
  var V083 = {
    "zh-CN": {
      "details.integritySummary": "归档：{mode}；页面 {pages}；资源统计 HTML {html} / CSS {css} / 图片 {images} / 字体 {fonts} / JS {js} / 其他 {other}；已下载 {downloaded}，已生成 {generated}；缺失/外部未收录 {missing}，跳过 {skipped}；完整性自检：{integrity}",
      "details.archiveModeMirror": "按来源主机目录的完整镜像", "details.archiveModeClean": "清洗阅读归档",
      "details.integrityOk": "通过", "details.integrityFailed": "失败（本地缺链/非相对路径/0字节等，未发布）",
      "details.integrityMissingList": "缺失/外部未收录资源清单（{n}）", "details.integritySkippedList": "跳过资源清单（{n}）", "details.integrityErrorList": "完整性自检错误（{n}）",
      "details.linkReportSummary": "链接发现（{pages} 页）：发现 {found}，纳入候选 {accepted}，超深度 {depth}，外域 {outside}，已访问 {visited}，robots 不允许 {robots}，排除 {excluded}，静态资源 {staticRes}，页数上限 {maxPages}",
      "field.relaxWholeSite": "放宽到整站（仅专家模式/默认不勾选）",
      "scan.rangeSummary": "预扫描范围确认：effective_path_prefix={prefix}；同源+同路径分支；默认深度安全上限={depth}；页数上限={pages}；外域链接/资源不请求，只保留超链接。",
      "details.rangeSummary": "抓取范围：path_prefix={prefix}；深度安全上限={depth}；页数上限={pages}", "details.autoPrefix": "自动推断",
      "details.resourceStatusSummary": "资源状态：成功 {success}；可重试失败 {retryable}；不可本地收录 {unavailable}；追踪器跳过 {tracker}；占位跳过 {placeholder}；其他失败 {otherFailed}；外部未收录 {external}",
      "error.integrity_failed": "本地归档完整性自检失败：存在缺失/空的历史引用、非相对本地路径或 0 字节文件；未发布缺资源的包，详情见报告。",
      "error.integrity_incomplete": "归档已生成但完整性报告仍列出缺失/外部未收录资源；任务不标记为成功，请查看缺失清单与报告。",
      "error.mirror_mode_invalid": "按来源主机目录镜像需要满血/专家模式且启用完整离线 HTML 样式输出。"
    },
    "en-US": {
      "details.integritySummary": "Archive: {mode}; pages {pages}; resources HTML {html} / CSS {css} / images {images} / fonts {fonts} / JS {js} / other {other}; downloaded {downloaded}, generated {generated}; missing/external uncollected {missing}, skipped {skipped}; integrity self-check: {integrity}",
      "details.archiveModeMirror": "host-directory complete mirror", "details.archiveModeClean": "cleaned reader archive",
      "details.integrityOk": "passed", "details.integrityFailed": "failed (local broken/non-relative/zero-byte; not published)",
      "details.integrityMissingList": "Missing/external uncollected resources ({n})", "details.integritySkippedList": "Skipped resources ({n})", "details.integrityErrorList": "Integrity self-check errors ({n})",
      "details.linkReportSummary": "Link discovery ({pages} pages): found {found}, accepted {accepted}, depth-limited {depth}, outside-scope {outside}, already visited {visited}, robots-blocked {robots}, excluded {excluded}, static resources {staticRes}, max-pages-limited {maxPages}",
      "field.relaxWholeSite": "Relax to entire site (expert only; off by default)",
      "scan.rangeSummary": "Prescan range: effective_path_prefix={prefix}; same-origin + same branch; depth safety cap={depth}; page limit={pages}; external links/resources are not requested and remain hyperlinks.",
      "details.rangeSummary": "Crawl range: path_prefix={prefix}; depth safety cap={depth}; page limit={pages}", "details.autoPrefix": "auto-inferred",
      "details.resourceStatusSummary": "Resource status: success {success}; retryable failed {retryable}; unavailable {unavailable}; tracker skipped {tracker}; placeholder skipped {placeholder}; other failed {otherFailed}; external uncollected {external}",
      "error.integrity_failed": "Local archive integrity self-check failed: missing/empty references, non-relative local paths or zero-byte files. The incomplete archive was not published; see the report.",
      "error.integrity_incomplete": "The archive was generated, but the integrity report still lists missing/external resources; the task is not marked successful. Inspect the missing list and report.",
      "error.mirror_mode_invalid": "Host-directory mirror mode requires full/expert mode with complete offline HTML styling enabled."
    }
  };
  ["zh-CN", "en-US", "zh-TW", "ja-JP", "ko-KR", "fr-FR", "de-DE", "es-ES", "ru-RU"].forEach(function (code) {
    window.I18N[code] = Object.assign({}, window.I18N[code] || {}, V083[code] || V083["en-US"]);
  });
})();
