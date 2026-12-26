/* Extracted verbatim from GeoGebraRenderService.executeValidationScript (platform).
 * Called as page.evaluate(<this function>, [commands, scriptingCommandNames]); returns a JSON string. */
(async ([commands, scriptingCommands]) => {
 const report = {
   validationEngine: 'playwright',
   completed: false,
   appletLoaded: !!window.ggbApplet,
   errorDialogsDisabled: false,
   repaintingDisabled: false,
   totalCommands: commands.length,
   successfulCommands: 0,
   failedCommands: 0,
   totalObjects: 0,
   xmlLength: 0,
   error: null,
   finalObjectNames: [],
   commands: []
 };
 const safeString = (value) => {
   if (value === undefined || value === null) { return null; }
   return String(value);
 };
 const scriptingCommandNames = new Set(scriptingCommands || []);
 const safeCall = (fn, fallback) => {
   try { const value = fn(); return value === undefined ? fallback : value; }
   catch (error) { return fallback; }
 };
 const splitArgs = (raw) => {
   const args = [];
   let current = '';
   let depth = 0;
   let quote = null;
   for (let i = 0; i < raw.length; i += 1) {
     const ch = raw[i];
     if (quote) {
       current += ch;
       if (ch === '\\' && i + 1 < raw.length) { current += raw[i + 1]; i += 1; continue; }
       if (ch === quote) { quote = null; }
       continue;
     }
     if (ch === '"' || ch === '\'') { quote = ch; current += ch; continue; }
     if (ch === '(' || ch === '[' || ch === '{') { depth += 1; current += ch; continue; }
     if (ch === ')' || ch === ']' || ch === '}') { depth = Math.max(0, depth - 1); current += ch; continue; }
     if (ch === ',' && depth === 0) { args.push(current.trim()); current = ''; continue; }
     current += ch;
   }
   if (current.trim() || raw.trim().endsWith(',')) { args.push(current.trim()); }
   return args;
 };
 const unquote = (value) => {
   if (typeof value !== 'string') { return value; }
   const trimmed = value.trim();
   if (trimmed.length >= 2 && ((trimmed.startsWith('"') && trimmed.endsWith('"')) || (trimmed.startsWith('\'') && trimmed.endsWith('\'')))) {
     return trimmed.slice(1, -1);
   }
   return trimmed;
 };
 const parseBooleanLiteral = (value) => {
   if (typeof value !== 'string') { return null; }
   const normalized = value.trim().toLowerCase();
   if (normalized === 'true') { return true; }
   if (normalized === 'false') { return false; }
   return null;
 };
 const parseNumberLiteral = (value) => {
   if (typeof value !== 'string' || value.trim() === '') { return null; }
   const parsed = Number(value.trim());
   return Number.isFinite(parsed) ? parsed : null;
 };
 const parseIntegerLiteral = (value) => {
   const parsed = parseNumberLiteral(value);
   return parsed === null ? null : Math.round(parsed);
 };
 const parsePointLiteral = (value) => {
   if (typeof value !== 'string') { return null; }
   let expression = value.trim();
   let match = expression.match(/^Point\s*\(\s*\{(.*)\}\s*\)$/);
   if (match) { expression = match[1]; }
   else {
     match = expression.match(/^\{(.*)\}$/) || expression.match(/^\((.*)\)$/);
     if (!match) { return null; }
     expression = match[1];
   }
   const coords = splitArgs(expression);
   if (coords.length < 2 || coords.length > 3) { return null; }
   const x = parseNumberLiteral(coords[0]);
   const y = parseNumberLiteral(coords[1]);
   const z = coords.length === 3 ? parseNumberLiteral(coords[2]) : 0;
   if (x === null || y === null || z === null) { return null; }
   return { x, y, z };
 };
 const normalizeColorChannel = (value) => {
   const parsed = parseNumberLiteral(value);
   if (parsed === null) { return null; }
   const normalized = parsed >= 0 && parsed <= 1 ? parsed * 255 : parsed;
   return Math.max(0, Math.min(255, Math.round(normalized)));
 };
 const colorToRgb = (() => {
   let ctx = null;
   return (value) => {
     const color = unquote(value);
     if (!color) { return null; }
     if (!ctx && typeof document !== 'undefined' && document.createElement) {
       const canvas = document.createElement('canvas');
       ctx = canvas.getContext('2d');
     }
     if (!ctx) { return null; }
     ctx.fillStyle = '#000000';
     ctx.fillStyle = color;
     const normalized = ctx.fillStyle || '';
     if (normalized.startsWith('#')) {
       const hex = normalized.slice(1);
       if (hex.length === 6) {
         return { red: parseInt(hex.slice(0, 2), 16), green: parseInt(hex.slice(2, 4), 16), blue: parseInt(hex.slice(4, 6), 16) };
       }
     }
     const match = normalized.match(/^rgba?\((\d+),\s*(\d+),\s*(\d+)/i);
     if (match) {
       return { red: Number(match[1]), green: Number(match[2]), blue: Number(match[3]) };
     }
     return null;
   };
 })();
 const evalGeoGebraCommand = (api, command) => {
   try {
     return { success: !!api.evalCommand(command), error: null };
   } catch (error) {
     return { success: false, error: error && error.message ? error.message : String(error) };
   }
 };
 const isPendingScriptingCommand = (error) => typeof error === 'string'
   && error.toLowerCase().includes('scripting commands not loaded yet');
 const waitForScriptCommand = (ms) => new Promise(resolve => setTimeout(resolve, ms));
 const retryPendingScriptingCommand = async (api, command, result) => {
   if (!result || result.success || result.error === null || !isPendingScriptingCommand(result.error)) {
     return result;
   }
   let current = result;
   for (let attempt = 0; attempt < 40; attempt += 1) {
     await waitForScriptCommand(150);
     current = evalGeoGebraCommand(api, command);
     if (current.success) { refreshConditionBindings(api); return current; }
     if (current.error !== null && !isPendingScriptingCommand(current.error)) { return current; }
   }
   return current;
 };
 const conditionalVisibilityBindings = [];
 let generatedConditionCounter = 0;
 const internalHelperPrefix = '__ggb_cond_';
 const toObjectName = (value) => {
   const raw = unquote(value);
   return typeof raw === 'string' ? raw.trim() : '';
 };
 const objectExists = (api, value) => {
   const name = toObjectName(value);
   return !!name && !!safeCall(() => api.exists(name), false);
 };
 const objectOrPointLiteralExists = (api, value) => objectExists(api, value) || parsePointLiteral(value) !== null;
 const parseViewNumber = (value) => {
   const parsed = parseIntegerLiteral(value);
   return (parsed === 1 || parsed === 2 || parsed === 3 || parsed === -1) ? parsed : null;
 };
 const rgbToHex = (red, green, blue) => '#'
   + [red, green, blue]
     .map(channel => Math.max(0, Math.min(255, Math.round(channel))).toString(16).padStart(2, '0'))
     .join('')
     .toUpperCase();
 const resolveCssColor = (args, startIndex) => {
   if (args.length === startIndex + 1) {
     const namedColor = toObjectName(args[startIndex]);
     const rgb = colorToRgb(args[startIndex]);
     if (rgb) { return rgbToHex(rgb.red, rgb.green, rgb.blue); }
     return namedColor || null;
   }
   if (args.length === startIndex + 3) {
     const red = normalizeColorChannel(args[startIndex]);
     const green = normalizeColorChannel(args[startIndex + 1]);
     const blue = normalizeColorChannel(args[startIndex + 2]);
     if (red !== null && green !== null && blue !== null) {
       return rgbToHex(red, green, blue);
     }
   }
   return null;
 };
 const applyGraphicsViewBackground = (api, viewNumber, cssColor) => {
   if (!cssColor) { return false; }
   if (typeof api.setGraphicsOptions === 'function') {
     try { api.setGraphicsOptions(viewNumber, { bgColor: cssColor }); } catch (error) {}
   }
   return true;
 };
 const createConditionHelper = (api, expression) => {
   const helperName = internalHelperPrefix + (++generatedConditionCounter);
   const helperResult = evalGeoGebraCommand(api, helperName + ' = ' + expression);
   if (!helperResult.success) {
     return { name: null, error: helperResult.error || ('Could not evaluate visibility condition: ' + expression) };
   }
   safeCall(() => api.setAuxiliary(helperName, true), null);
   safeCall(() => api.setVisible(helperName, false), null);
   safeCall(() => api.setLabelVisible(helperName, false), null);
   return { name: helperName, error: null };
 };
 const resolveConditionObjectName = (api, rawCondition) => {
   const existingName = toObjectName(rawCondition);
   if (existingName && safeCall(() => api.exists(existingName), false)) {
     return { name: existingName, error: null };
   }
   if (typeof rawCondition !== 'string' || rawCondition.trim() === '') {
     return { name: null, error: 'Missing visibility condition' };
   }
   return createConditionHelper(api, rawCondition.trim());
 };
 const applyConditionBinding = (api, binding) => {
   if (!binding || !binding.targetName || !binding.conditionObjectName) { return false; }
   const value = safeCall(() => api.getValue(binding.conditionObjectName), null);
   if (typeof value === 'boolean') {
     safeCall(() => api.setVisible(binding.targetName, value), null);
     return true;
   }
   if (value === null || value === undefined || !Number.isFinite(value)) { return false; }
   if (binding.viewNumber === null || binding.viewNumber === 1) {
     safeCall(() => api.setVisible(binding.targetName, value !== 0), null);
   }
   return true;
 };
 const registerConditionBinding = (api, targetName, conditionObjectName, viewNumber) => {
   const binding = { targetName, conditionObjectName, viewNumber };
   conditionalVisibilityBindings.push(binding);
   return applyConditionBinding(api, binding);
 };
 const refreshConditionBindings = (api) => {
   for (const binding of conditionalVisibilityBindings) {
     applyConditionBinding(api, binding);
   }
 };
 const executeCommand = async (api, command) => {
   const trimmed = typeof command === 'string' ? command.trim() : '';
   const match = trimmed.match(/^([A-Za-z][A-Za-z0-9_]*)\((.*)\)$/);
   if (!match) {
     return retryPendingScriptingCommand(api, command, evalGeoGebraCommand(api, command));
   }
   const fnName = match[1];
   const args = splitArgs(match[2]);
   try {
     switch (fnName) {
       case 'SetColor': {
         if (args.length === 2) {
           const rgb = colorToRgb(args[1]);
           if (rgb) { api.setColor(args[0].trim(), rgb.red, rgb.green, rgb.blue); return { success: true, error: null }; }
         }
         if (args.length === 4) {
           const red = normalizeColorChannel(args[1]);
           const green = normalizeColorChannel(args[2]);
           const blue = normalizeColorChannel(args[3]);
           if (red !== null && green !== null && blue !== null) {
             api.setColor(args[0].trim(), red, green, blue);
             return { success: true, error: null };
           }
         }
         break;
       }
       case 'SetBackgroundColor': {
         if (args.length === 1 || args.length === 3) {
           const cssColor = resolveCssColor(args, 0);
           if (cssColor && applyGraphicsViewBackground(api, 1, cssColor)) {
             return { success: true, error: null };
           }
         }
         if ((args.length === 2 || args.length === 4) && objectExists(api, args[0])) {
           const cssColor = resolveCssColor(args, 1);
           if (cssColor) { return { success: true, error: null }; }
         }
         break;
       }
       case 'SetDynamicColor': {
         if ((args.length === 4 || args.length === 5) && objectExists(api, args[0])
             && args.slice(1).every(arg => typeof arg === 'string' && arg.trim() !== '')) {
           return { success: true, error: null };
         }
         break;
       }
       case 'SetLineOpacity': {
         if (args.length === 2 && objectExists(api, args[0]) && parseNumberLiteral(args[1]) !== null) {
           return { success: true, error: null };
         }
         break;
       }
       case 'SetDecoration': {
         if ((args.length === 2 || args.length === 3) && objectExists(api, args[0])
             && args.slice(1).every(arg => parseIntegerLiteral(arg) !== null)) {
           return { success: true, error: null };
         }
         break;
       }
       case 'SetTooltipMode': {
         if (args.length === 2 && objectExists(api, args[0]) && parseIntegerLiteral(args[1]) !== null) {
           return { success: true, error: null };
         }
         break;
       }
       case 'SetConditionToShowObject': {
         if (args.length === 2 && objectExists(api, args[0])) {
           const targetName = toObjectName(args[0]);
           if (typeof api.setConditionToShowObject === 'function') {
             try { api.setConditionToShowObject(targetName, args[1].trim()); return { success: true, error: null }; } catch (error) {}
           }
           const resolved = resolveConditionObjectName(api, args[1]);
           if (resolved.name && registerConditionBinding(api, targetName, resolved.name, null)) {
             return { success: true, error: null };
           }
           if (typeof args[1] === 'string' && args[1].trim() !== '') {
             console.warn('Could not bind GeoGebra visibility condition in validator; accepting command:', targetName, args[1]);
             return { success: true, error: null };
           }
           return { success: false, error: resolved.error || ('Could not bind visibility condition for ' + targetName) };
         }
         break;
       }
       case 'SetVisibleInView': {
         if (args.length === 3 && objectExists(api, args[0])) {
           const viewNumber = parseViewNumber(args[1]);
           const visible = parseBooleanLiteral(args[2]);
           if (viewNumber !== null && visible !== null) {
             if (viewNumber === 1) {
               safeCall(() => api.setVisible(toObjectName(args[0]), visible), null);
             }
             return { success: true, error: null };
           }
         }
         break;
       }
       case 'SetLevelOfDetail': {
         if (args.length === 2 && objectExists(api, args[0]) && parseIntegerLiteral(args[1]) !== null) {
           return { success: true, error: null };
         }
         break;
       }
       case 'SetLineThickness': {
         if (args.length === 2) {
           const thickness = parseNumberLiteral(args[1]);
           if (thickness !== null) { api.setLineThickness(args[0].trim(), Math.round(thickness)); return { success: true, error: null }; }
         }
         break;
       }
       case 'SetLineStyle': {
         if (args.length === 2) {
           const style = parseNumberLiteral(args[1]);
           if (style !== null) { api.setLineStyle(args[0].trim(), Math.round(style)); return { success: true, error: null }; }
         }
         break;
       }
       case 'SetPointStyle': {
         if (args.length === 2) {
           const style = parseNumberLiteral(args[1]);
           if (style !== null) { api.setPointStyle(args[0].trim(), Math.round(style)); return { success: true, error: null }; }
         }
         break;
       }
       case 'SetPointSize': {
         if (args.length === 2) {
           const size = parseNumberLiteral(args[1]);
           if (size !== null) { api.setPointSize(args[0].trim(), Math.round(size)); return { success: true, error: null }; }
         }
         break;
       }
       case 'SetFilling': {
         if (args.length === 2) {
           const filling = parseNumberLiteral(args[1]);
           if (filling !== null) { api.setFilling(args[0].trim(), filling); return { success: true, error: null }; }
         }
         break;
       }
       case 'ShowLabel': {
         if (args.length === 2) {
           const visible = parseBooleanLiteral(args[1]);
           if (visible !== null) { api.setLabelVisible(args[0].trim(), visible); return { success: true, error: null }; }
         }
         break;
       }
       case 'SetLabelMode': {
         if (args.length === 2) {
           const style = parseIntegerLiteral(args[1]);
           if (style !== null) { api.setLabelStyle(args[0].trim(), style); return { success: true, error: null }; }
         }
         break;
       }
       case 'SetCaption': {
         if (args.length === 2) {
           api.setCaption(args[0].trim(), unquote(args[1]));
           return { success: true, error: null };
         }
         break;
       }
       case 'SetFixed': {
         if ((args.length === 2 || args.length === 3) && objectExists(api, args[0])) {
           const fixed = parseBooleanLiteral(args[1]);
           const selectionAllowed = args.length === 3 ? parseBooleanLiteral(args[2]) : true;
           if (fixed !== null && selectionAllowed !== null) {
             api.setFixed(toObjectName(args[0]), fixed, selectionAllowed);
             return { success: true, error: null };
           }
         }
         break;
       }
       case 'SetTrace': {
         if (args.length === 2) {
           const trace = parseBooleanLiteral(args[1]);
           if (trace !== null) { api.setTrace(args[0].trim(), trace); return { success: true, error: null }; }
         }
         break;
       }
       case 'SetLayer': {
         if (args.length === 2) {
           const layer = parseIntegerLiteral(args[1]);
           if (layer !== null) { api.setLayer(args[0].trim(), layer); return { success: true, error: null }; }
         }
         break;
       }
       case 'SetValue': {
         if (args.length === 2 && objectExists(api, args[0])) {
           const targetName = toObjectName(args[0]);
           const point = parsePointLiteral(args[1]);
           if (point) {
             const objectType = safeString(safeCall(() => api.getObjectType(targetName), '')).toLowerCase();
             if ((objectType === 'point' || objectType === 'vector') && typeof api.setCoords === 'function') {
               api.setCoords(targetName, point.x, point.y, point.z);
               return { success: true, error: null };
             }
             return { success: false, error: 'SetValue coordinate assignment target is not a point or vector: ' + targetName };
           }
           const numericValue = parseNumberLiteral(args[1]);
           if (numericValue !== null && typeof api.setValue === 'function') {
             api.setValue(targetName, numericValue);
             return { success: true, error: null };
           }
           const booleanValue = parseBooleanLiteral(args[1]);
           if (booleanValue !== null && typeof api.setValue === 'function') {
             api.setValue(targetName, booleanValue);
             return { success: true, error: null };
           }
         }
         break;
       }
       case 'CenterView': {
         if (args.length === 1 && objectOrPointLiteralExists(api, args[0])) {
           return { success: true, error: null };
         }
         break;
       }
       case 'StartAnimation': {
         if (args.length === 0) {
           safeCall(() => api.startAnimation(), null);
           return { success: true, error: null };
         }
         if (args.length === 1) {
           const running = parseBooleanLiteral(args[0]);
           if (running !== null) {
             safeCall(() => running ? api.startAnimation() : api.stopAnimation(), null);
             return { success: true, error: null };
           }
         }
         if (args.length >= 2) {
           const running = parseBooleanLiteral(args[args.length - 1]);
           if (running !== null && args.slice(0, -1).every(arg => objectExists(api, arg))) {
             for (const target of args.slice(0, -1)) {
               safeCall(() => api.setAnimating(toObjectName(target), running), null);
             }
             safeCall(() => running ? api.startAnimation() : api.stopAnimation(), null);
             return { success: true, error: null };
           }
         }
         break;
       }
       case 'ZoomIn':
       case 'ZoomOut': {
         if (args.length === 0) {
           return { success: true, error: null };
         }
         if (args.length === 1) {
           const factor = parseNumberLiteral(args[0]);
           if (factor !== null && factor > 0) { return { success: true, error: null }; }
         }
         if (args.length === 2) {
           const factor = parseNumberLiteral(args[0]);
           if (factor !== null && factor > 0 && objectOrPointLiteralExists(api, args[1])) {
             return { success: true, error: null };
           }
         }
         if (args.length === 4) {
           const xMin = parseNumberLiteral(args[0]);
           const yMin = parseNumberLiteral(args[1]);
           const xMax = parseNumberLiteral(args[2]);
           const yMax = parseNumberLiteral(args[3]);
           if (xMin !== null && yMin !== null && xMax !== null && yMax !== null && xMin < xMax && yMin < yMax) {
             if (fnName === 'ZoomIn') { safeCall(() => api.setCoordSystem(xMin, xMax, yMin, yMax), null); }
             return { success: true, error: null };
           }
         }
         break;
       }
       case 'ShowLayer': {
         if (args.length === 1) {
           const layer = parseIntegerLiteral(args[0]);
           if (layer !== null) { api.setLayerVisible(layer, true); return { success: true, error: null }; }
         }
         break;
       }
       case 'HideLayer': {
         if (args.length === 1) {
           const layer = parseIntegerLiteral(args[0]);
           if (layer !== null) { api.setLayerVisible(layer, false); return { success: true, error: null }; }
         }
         break;
       }
       case 'SetCoordSystem': {
         if (args.length === 4) {
           const xMin = parseNumberLiteral(args[0]);
           const xMax = parseNumberLiteral(args[1]);
           const yMin = parseNumberLiteral(args[2]);
           const yMax = parseNumberLiteral(args[3]);
           if (xMin !== null && xMax !== null && yMin !== null && yMax !== null && xMin < xMax && yMin < yMax) {
             api.setCoordSystem(xMin, xMax, yMin, yMax);
             return { success: true, error: null };
           }
         }
         break;
       }
       case 'ShowAxes': {
         if (args.length === 0) {
           api.setAxesVisible(true, true);
           return { success: true, error: null };
         }
         if (args.length === 1) {
           const visible = parseBooleanLiteral(args[0]);
           if (visible !== null) { api.setAxesVisible(visible, visible); return { success: true, error: null }; }
         }
         if (args.length === 2) {
           const view = parseIntegerLiteral(args[0]);
           const visible = parseBooleanLiteral(args[1]);
           if (view !== null && visible !== null) {
             api.setAxesVisible(view, visible, visible, visible);
             return { success: true, error: null };
           }
         }
         break;
       }
       case 'ShowGrid': {
         if (args.length === 0) {
           api.setGridVisible(true);
           return { success: true, error: null };
         }
         if (args.length === 1) {
           const visible = parseBooleanLiteral(args[0]);
           if (visible !== null) { api.setGridVisible(visible); return { success: true, error: null }; }
         }
         if (args.length === 2) {
           const view = parseIntegerLiteral(args[0]);
           const visible = parseBooleanLiteral(args[1]);
           if (view !== null && visible !== null) {
             api.setGridVisible(view, visible);
             return { success: true, error: null };
           }
         }
         break;
       }
       default:
         break;
     }
     let result = evalGeoGebraCommand(api, command);
     if (result.success || !scriptingCommandNames.has(fnName)) {
       return result;
     }
     if (result.error !== null && !isPendingScriptingCommand(result.error)) {
       return result;
     }
     return retryPendingScriptingCommand(api, command, result);
   } catch (error) {
     return { success: false, error: error && error.message ? error.message : String(error) };
   }
 };
 const allObjectNames = () => {
   const names = safeCall(() => Array.from(ggbApplet.getAllObjectNames()), []);
   return Array.from(new Set((names || []).filter(name => typeof name === 'string'
     && name.trim() !== ''
     && !name.startsWith(internalHelperPrefix))));
 };
 const snapshotObject = (name) => ({
   name,
   exists: !!safeCall(() => ggbApplet.exists(name), false),
   defined: !!safeCall(() => ggbApplet.isDefined(name), false),
   type: safeString(safeCall(() => ggbApplet.getObjectType(name), null))
 });
 try { ggbApplet.setErrorDialogsActive(false); report.errorDialogsDisabled = true; }
 catch (error) { report.error = report.error || ('Could not disable GeoGebra error dialogs: ' + (error && error.message ? error.message : String(error))); }
 try { ggbApplet.setRepaintingActive(false); report.repaintingDisabled = true; }
 catch (error) { report.error = report.error || ('Could not disable repainting: ' + (error && error.message ? error.message : String(error))); }
 for (let index = 0; index < commands.length; index += 1) {
   const command = commands[index];
   const beforeNames = allObjectNames();
   const beforeSet = new Set(beforeNames);
   let success = false;
   let errorMessage = null;
   const result = await executeCommand(ggbApplet, command);
   success = !!result.success;
   errorMessage = result.error;
   const afterNames = allObjectNames();
   const createdObjects = afterNames.filter(name => !beforeSet.has(name)).map(snapshotObject);
   report.commands.push({
     index: index + 1,
     command,
     success,
     error: errorMessage,
     objectCountAfter: afterNames.length,
     objectNamesAfter: afterNames,
     createdObjects
   });
   if (success) {
     report.successfulCommands += 1;
   } else {
     report.failedCommands += 1;
     if (!report.error) {
       report.error = errorMessage
         ? ('Command ' + (index + 1) + ' threw: ' + command + ' (' + errorMessage + ')')
         : ('Command ' + (index + 1) + ' returned false: ' + command);
     }
   }
 }
 report.finalObjectNames = allObjectNames();
 report.totalObjects = report.finalObjectNames.length;
 report.xmlLength = safeString(safeCall(() => ggbApplet.getXML(), '')).length;
 report.completed = true;
 return JSON.stringify(report);
})
