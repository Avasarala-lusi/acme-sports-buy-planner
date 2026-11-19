import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import ts from "typescript";

const source = await readFile(new URL("../src/lib/delayQuestion.ts", import.meta.url), "utf8");
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext } }).outputText;
const { interpretDelay } = await import("data:text/javascript;base64," + Buffer.from(compiled).toString("base64"));
const factories = [
  { factory_id: "ACME-VN01", country: "Vietnam" },
  { factory_id: "ACME-CN04", country: "China" },
];
for (const question of [
  "What if Vietnam is two weeks late?",
  "What if the Vietnam factory is delayed by 14 days?",
  "Delay production at ACME-VN01 by fourteen days",
]) {
  assert.deepEqual(interpretDelay(question, factories).proposal, { factory: "ACME-VN01", days: 14 });
}
for (const question of [
  "asdf123", "What if Vietnam closes for two weeks?", "What if Vietnam is not two weeks late?",
  "What if Vietnam and China are two weeks late?", "What if Vietnam is 0 days late?",
  "What if Vietnam is 61 days late?", "What if Vietnam is 1.5 days late?",
  "What if Vietnam is -2 days late?", "What if Vietnam is two months late?",
  "What if Vietnam is delayed?", "What if Vietnam is late?", "What if France is two weeks late?",
  "What if Vietnam is two weeks late and hold Costco?",
]) {
  assert.equal(interpretDelay(question, factories).proposal, undefined, question);
}
console.log("Delay question tests passed");

assert.match(interpretDelay("What if Vietnam is late?", factories).message, /How long/);

for (const question of [
  "what if vietnam is late for 4 days",
  "What if Vietnam is late by four days?",
  "What if the Vietnam factory is delayed for 4 days?",
  "What if Vietnam is four days late?",
]) {
  assert.deepEqual(interpretDelay(question, factories).proposal, { factory: "ACME-VN01", days: 4 });
}
for (const question of [
  "What if Vietnam is not late for 4 days?",
  "What if Vietnam is late for 4 days and China for 7 days?",
  "What if Vietnam is late for -4 days?",
  "What if Vietnam is late for 64 days?",
]) {
  assert.equal(interpretDelay(question, factories).proposal, undefined, question);
}
