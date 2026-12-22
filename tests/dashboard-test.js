'use strict';

// Execute the actual LuCI view with a minimal DOM and controllable RPC results.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const base = 'package/luci-app-m28c/htdocs/luci-static/resources/';
const source = fs.readFileSync(base + 'view/m28c/dashboard.js', 'utf8');
const css = fs.readFileSync(base + 'm28c/dashboard.css', 'utf8');
function E(tag, attrs = {}, children = []) {
	return {
		tag, attrs, children: Array.isArray(children) ? children : [children],
		get firstChild() { return this.children[0]; },
		appendChild(child) { this.children.push(child); },
		removeChild(child) { this.children.splice(this.children.indexOf(child), 1); },
		setAttribute(key, value) { attrs[key] = value; },
		classList: { toggle() {} }
	};
}
function text(node) {
	return node && node.children ? node.textContent || node.children.map(text).join('') : String(node);
}
const values = { board: { model: 'MangoPi M28C' }, info: { uptime: 0 }, getMountPoints: [],
	temperatures: { cpu: 45555, modem: 34000 } };
const rpc = { declare: spec => () => values[spec.method] === undefined ?
	Promise.reject(new Error('unavailable')) : Promise.resolve(values[spec.method]) };
const L = { resource: path => path, resolveDefault: (promise, fallback) => promise.catch(() => fallback) };
let tick;
const poll = { add(fn, interval) { assert.equal(interval, 10); tick = fn; } };
const ui = { menu: { load: async () => ({}) } };
const document = { createElementNS: (_, tag) => E(tag) };
const dashboard = new Function('view', 'rpc', 'poll', 'ui', 'L', 'E', 'document', source)(
	{extend: view => view}, rpc, poll, ui, L, E, document);

(async () => {
	const page = dashboard.render(await dashboard.load());
	const hero = page.children.find(child => child.attrs.class === 'm28c-hero');
	assert.match(text(hero), /CPU 温度45\.6 °C模组温度34\.0 °C/);
	assert.doesNotMatch(text(page), /null|undefined|NaN/);
	assert.match(css, /\.m28c-dashboard\s*\{[^}]*\bwidth: 100%;[^}]*margin: 0;/);
	values.temperatures = { cpu: 0, modem: -273000 };
	values.info.uptime = 100000;
	await tick();
	assert.match(text(hero), /CPU 温度0\.0 °C模组温度暂不可用/);
	assert.doesNotMatch(text(page), /null|undefined|NaN|34\.0 °C/);
	delete values.temperatures;
	await tick();
	assert.match(text(hero), /CPU 温度暂不可用模组温度暂不可用/);
	assert.match(text(page), /1天3时46分/);
	values.temperatures = { cpu: 46000, modem: 32000 };
	await tick();
	assert.match(text(hero), /CPU 温度46\.0 °C模组温度32\.0 °C/);
	console.log('M28C dashboard initial render, refresh, sensor failure and recovery checks passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
