/* Extracted from GeoGebraRenderService.extractGeometry (platform). The only change: the view window is passed in
 * as the third argument `view` = {xMin, xMax, yMin, yMax} instead of being spliced in by Java.
 * Called as page.evaluate(<this function>, [figureName, scenesJson, view]); returns a JSON string. */
([figureName, scenesJson, view]) => {
 const safeCall = (fn, fallback) => {
   try { const v = fn(); return v === undefined ? fallback : v; }
   catch (e) { return fallback; }
 };
 const safeNumber = (v) => {
   if (v === null || v === undefined || !Number.isFinite(v)) return null;
   return Math.round(v * 1000000) / 1000000;
 };
 const api = window.ggbApplet;
 if (!api) { return JSON.stringify({ error: 'GeoGebra applet not available' }); }
 let rawNames = null;
 try { rawNames = api.getAllObjectNames(); } catch (e) { return JSON.stringify({ error: 'getAllObjectNames() threw: ' + e }); }
 if (!rawNames) { return JSON.stringify({ error: 'getAllObjectNames() returned null/undefined' }); }
 const internalHelperPrefix = '__ggb_cond_';
 const allNames = (typeof rawNames === 'string' ? rawNames.split(',').filter(s => s.trim()) : Array.from(rawNames))
   .filter(name => typeof name === 'string' && !name.startsWith(internalHelperPrefix));
 const TEXT_CHAR_WIDTH = 0.15;
 const TEXT_HEIGHT = 0.4;
 const POINT_RADIUS = 0.15;
 const LINE_PADDING = 0.05;
 const VIEW_MIN = [view.xMin, view.yMin, 0];
 const VIEW_MAX = [view.xMax, view.yMax, 0];
 const point3 = (x, y) => [safeNumber(x), safeNumber(y), 0];
 const validPoint = (p) => Array.isArray(p) && p.length >= 2 && p[0] !== null && p[1] !== null;
 const objectPoint = (name) => {
   const px = safeNumber(safeCall(() => api.getXcoord(name), null));
   const py = safeNumber(safeCall(() => api.getYcoord(name), null));
   return px !== null && py !== null ? [px, py, 0] : null;
 };
 const boundsFromPoints = (points, pad) => {
   const usable = (points || []).filter(validPoint);
   if (!usable.length) return null;
   let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
   for (const p of usable) { minX = Math.min(minX, p[0]); minY = Math.min(minY, p[1]); maxX = Math.max(maxX, p[0]); maxY = Math.max(maxY, p[1]); }
   const padding = pad || 0;
   return { min: [safeNumber(minX - padding), safeNumber(minY - padding), 0], max: [safeNumber(maxX + padding), safeNumber(maxY + padding), 0] };
 };
 const namesFromText = (text, selfName) => {
   const seen = new Set();
   const refs = [];
   const source = String(text || '');
   const re = /[A-Za-z][A-Za-z0-9_']*/g;
   let match;
   while ((match = re.exec(source)) !== null) {
     const token = match[0];
     if (token === selfName || seen.has(token) || !allNames.includes(token)) continue;
     seen.add(token);
     refs.push(token);
   }
   return refs;
 };
 const referencedPoints = (selfName, ...sources) => {
   const result = [];
   const seen = new Set();
   for (const source of sources) {
     for (const ref of namesFromText(source, selfName)) {
       if (seen.has(ref)) continue;
       const refType = String(safeCall(() => api.getObjectType(ref), '') || '').toLowerCase();
       if (refType !== 'point') continue;
       const p = objectPoint(ref);
       if (validPoint(p)) { seen.add(ref); result.push({ name: ref, point: p }); }
     }
   }
   return result;
 };
 const distance = (a, b) => validPoint(a) && validPoint(b) ? Math.hypot(a[0] - b[0], a[1] - b[1]) : null;
 const clipLineToView = (a, b, typeLower) => {
   if (!validPoint(a) || !validPoint(b)) return null;
   const dx = b[0] - a[0], dy = b[1] - a[1];
   if (Math.hypot(dx, dy) < 1e-9) return null;
   const ts = [];
   const pushIfInside = (t) => { const x = a[0] + t * dx, y = a[1] + t * dy; if (x >= VIEW_MIN[0] - 1e-9 && x <= VIEW_MAX[0] + 1e-9 && y >= VIEW_MIN[1] - 1e-9 && y <= VIEW_MAX[1] + 1e-9) ts.push(t); };
   if (Math.abs(dx) > 1e-9) { pushIfInside((VIEW_MIN[0] - a[0]) / dx); pushIfInside((VIEW_MAX[0] - a[0]) / dx); }
   if (Math.abs(dy) > 1e-9) { pushIfInside((VIEW_MIN[1] - a[1]) / dy); pushIfInside((VIEW_MAX[1] - a[1]) / dy); }
   if (typeLower === 'ray') { ts.push(0); ts.push(Math.max(1, ...ts.filter(t => t >= 0))); }
   else { ts.push(-1000); ts.push(1000); }
   const usable = ts.filter(t => Number.isFinite(t) && (typeLower !== 'ray' || t >= -1e-9)).sort((x, y) => x - y);
   if (usable.length < 2) return null;
   const t0 = usable[0], t1 = usable[usable.length - 1];
   return [[safeNumber(a[0] + t0 * dx), safeNumber(a[1] + t0 * dy), 0], [safeNumber(a[0] + t1 * dx), safeNumber(a[1] + t1 * dy), 0]];
 };
 const sampleCircle = (center, radius) => {
   if (!validPoint(center) || radius === null || !Number.isFinite(radius) || radius <= 0) return [];
   const pts = [];
   for (let i = 0; i < 16; i++) { const t = Math.PI * 2 * i / 16; pts.push([safeNumber(center[0] + radius * Math.cos(t)), safeNumber(center[1] + radius * Math.sin(t)), 0]); }
   return pts;
 };
 const numericValue = (text) => { const m = String(text || '').match(/-?\d+(?:\.\d+)?/); return m ? safeNumber(Number(m[0])) : null; };

 function snapshotElements(names) {
   const elements = [];
   for (const name of names) {
     const type = safeCall(() => api.getObjectType(name), 'unknown');
     const visible = safeCall(() => api.getVisible(name), true);
     const x = safeNumber(safeCall(() => api.getXcoord(name), null));
     const y = safeNumber(safeCall(() => api.getYcoord(name), null));
     const caption = safeCall(() => api.getCaption(name), null);
     const defString = safeCall(() => api.getDefinitionString(name), null);
     const valueString = safeCall(() => api.getValueString(name), null);
     let bounds = null;
     let center = null;
     let displayText = null;
     let semanticClass = 'unknown';
     let geometryType = null;
     let geometryPoints = [];
     let geometryMeasurements = {};
     let viewportClipped = false;
     let evaluationShape = null;
     const typeLower = (type || '').toLowerCase();
     if (typeLower === 'point') {
       semanticClass = 'point';
       if (x !== null && y !== null) {
         center = [x, y, 0];
         geometryType = 'point';
         geometryPoints = [center];
         evaluationShape = { type: 'point', center: center, radius: POINT_RADIUS };
         bounds = {
           min: [x - POINT_RADIUS, y - POINT_RADIUS, 0],
           max: [x + POINT_RADIUS, y + POINT_RADIUS, 0]
         };
       }
     } else if (typeLower === 'text') {
       semanticClass = 'text';
       displayText = valueString || caption || name;
       if (x !== null && y !== null) {
         const textLen = (displayText || '').length || 1;
         const width = textLen * TEXT_CHAR_WIDTH;
         center = [x + width / 2, y + TEXT_HEIGHT / 2, 0];
         geometryType = 'text';
         geometryPoints = [[x, y, 0], center];
         geometryMeasurements = { width: safeNumber(width), height: TEXT_HEIGHT };
         evaluationShape = { type: 'bbox', min: [x, y, 0], max: [x + width, y + TEXT_HEIGHT, 0] };
         bounds = {
           min: [x, y, 0],
           max: [x + width, y + TEXT_HEIGHT, 0]
         };
       }
     } else if (typeLower === 'line' || typeLower === 'ray' || typeLower === 'segment') {
       semanticClass = 'line';
       const refs = referencedPoints(name, defString, valueString);
       const endpoints = refs.map(r => r.point).filter(validPoint).slice(0, 2);
       if (endpoints.length >= 2) {
         let visibleSegment = endpoints;
         if (typeLower === 'line' || typeLower === 'ray') {
           const clipped = clipLineToView(endpoints[0], endpoints[1], typeLower);
           if (clipped) { visibleSegment = clipped; viewportClipped = true; }
         }
         geometryType = typeLower;
         geometryPoints = visibleSegment;
         const len = distance(visibleSegment[0], visibleSegment[1]);
         geometryMeasurements = { length: len };
         evaluationShape = { type: 'segment', points: visibleSegment, source_type: typeLower, defining_points: refs.map(r => r.name) };
         bounds = boundsFromPoints(visibleSegment, LINE_PADDING);
         center = [(visibleSegment[0][0] + visibleSegment[1][0]) / 2, (visibleSegment[0][1] + visibleSegment[1][1]) / 2, 0];
       }
     } else if (typeLower === 'circle' || typeLower === 'ellipse' || typeLower === 'conic') {
       semanticClass = 'shape';
       const refs = referencedPoints(name, defString, valueString);
       const centerPoint = validPoint(objectPoint(name)) ? objectPoint(name) : (refs.length ? refs[0].point : null);
       let radius = null;
       if (refs.length >= 2 && validPoint(centerPoint)) { radius = distance(centerPoint, refs[1].point); }
       if ((radius === null || !Number.isFinite(radius) || radius <= 0) && valueString) { radius = numericValue(valueString); }
       geometryType = typeLower === 'circle' ? 'circle' : typeLower;
       if (validPoint(centerPoint) && radius !== null && Number.isFinite(radius) && radius > 0) {
         center = centerPoint;
         const samples = sampleCircle(centerPoint, radius);
         geometryPoints = [centerPoint, ...samples];
         geometryMeasurements = { radius: radius, diameter: safeNumber(radius * 2) };
         evaluationShape = { type: 'circle', center: centerPoint, radius: radius, sample_points: samples };
         bounds = { min: [safeNumber(centerPoint[0] - radius), safeNumber(centerPoint[1] - radius), 0], max: [safeNumber(centerPoint[0] + radius), safeNumber(centerPoint[1] + radius), 0] };
       }
     } else if (typeLower === 'polygon') {
       semanticClass = 'shape';
       const refs = referencedPoints(name, defString, valueString);
       const vertices = refs.map(r => r.point).filter(validPoint);
       geometryType = 'polygon';
       if (vertices.length >= 3) {
         geometryPoints = vertices;
         let area = 0;
         for (let i = 0; i < vertices.length; i++) { const a = vertices[i], b = vertices[(i + 1) % vertices.length]; area += a[0] * b[1] - b[0] * a[1]; }
         geometryMeasurements = { area: safeNumber(Math.abs(area) / 2) };
         evaluationShape = { type: 'polygon', points: vertices, vertex_names: refs.map(r => r.name) };
         bounds = boundsFromPoints(vertices, LINE_PADDING);
         center = [safeNumber(vertices.reduce((s, p) => s + p[0], 0) / vertices.length), safeNumber(vertices.reduce((s, p) => s + p[1], 0) / vertices.length), 0];
       }
     } else if (typeLower === 'numeric' || typeLower === 'angle') {
       semanticClass = 'formula';
       displayText = valueString;
       geometryType = typeLower === 'angle' ? 'angle' : 'formula';
       const angleValue = numericValue(valueString);
       if (angleValue !== null) { geometryMeasurements = { value: angleValue }; }
       if (x !== null && y !== null) {
         const textLen = (displayText || name).length || 1;
         const width = textLen * TEXT_CHAR_WIDTH;
         center = [x + width / 2, y + TEXT_HEIGHT / 2, 0];
         geometryPoints = [[x, y, 0], center];
         evaluationShape = { type: 'bbox', min: [x, y, 0], max: [x + width, y + TEXT_HEIGHT, 0] };
         bounds = { min: [x, y, 0], max: [x + width, y + TEXT_HEIGHT, 0] };
       }
     }
     if (!geometryType && bounds) { geometryType = semanticClass; evaluationShape = { type: 'bbox', min: bounds.min, max: bounds.max }; }
     elements.push({
       stable_id: 'ggb-' + name,
       name: name,
       semantic_name: name,
       class_name: type,
       semantic_class: semanticClass,
       display_text: displayText,
       visible: visible,
       center: center,
       bounds: bounds,
       geometry_type: geometryType,
       geometry_points: geometryPoints,
       geometry_measurements: geometryMeasurements,
       viewport_clipped: viewportClipped,
       evaluation_shape: evaluationShape,
       top_level_stable_id: 'ggb-' + name,
       element_path: String(elements.length),
       sample_order: elements.length
     });
   }
   return elements;
 }

 const scenes = JSON.parse(scenesJson);
 const samples = [];

 if (scenes.length === 0) {
   const elements = snapshotElements(allNames);
   samples.push({
     sample_id: 'geogebra-initial',
     play_index: null,
     play_type: 'geogebra',
     sample_role: 'geogebra_construction',
     scene_method: 'construct',
     source_line: null,
     source_code: null,
     animation_time_seconds: null,
     scene_time_seconds: 0,
     trigger: 'construction_complete',
     element_count: elements.length,
     elements: elements
   });
 } else {
   for (let i = 0; i < scenes.length; i++) {
     const scene = scenes[i];
     const showSet = new Set(scene.show || []);
     const hideSet = new Set(scene.hide || []);
     for (const name of allNames) {
       if (showSet.has(name)) {
         try { api.setVisible(name, true); } catch(e) {}
       } else if (hideSet.has(name)) {
         try { api.setVisible(name, false); } catch(e) {}
       }
     }
     const elements = snapshotElements(allNames).filter(e => e.visible);
     samples.push({
       sample_id: scene.id || ('scene-' + (i + 1)),
       play_index: i,
       play_type: 'geogebra',
       sample_role: 'scene_final',
       scene_method: 'construct',
       source_line: null,
       source_code: null,
       animation_time_seconds: null,
       scene_time_seconds: i,
       trigger: 'scene_visible',
       element_count: elements.length,
       elements: elements
     });
   }
 }

 const report = {
   scene_name: figureName,
   report_type: 'geogebra_element_report',
   report_version: 1,
   frame_bounds: {
     min: [view.xMin, view.yMin, 0],
     max: [view.xMax, view.yMax, 0],
     width: view.xMax - view.xMin,
     height: view.yMax - view.yMin
   },
   element_bounds_space: 'world',
   sample_count: samples.length,
   samples: samples
 };
 return JSON.stringify(report, null, 2);
}
