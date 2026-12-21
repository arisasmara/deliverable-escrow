import { readFileSync } from "node:fs";
import { createClient, createAccount } from "genlayer-js";
import { studionet } from "genlayer-js/chains";

const EXPECTED = "0x2E4414573d6133c647aEaBC73D0148Bc18fe3CA0";
let key = readFileSync(
  process.env.HOME + "/.genlayer/agent-wallet.key",
  "utf8"
).trim();
if (!key.startsWith("0x")) key = "0x" + key;
const account = createAccount(key);
if (account.address.toLowerCase() !== EXPECTED.toLowerCase()) {
  console.error("wallet mismatch, aborting:", account.address);
  process.exit(1);
}
const client = createClient({ chain: studionet, account });
const code = readFileSync("contract.py", "utf8");
const estimate = await client.estimateTransactionFees();
console.log("fee estimate keys:", Object.keys(estimate));
const fees = {
  distribution: estimate.distribution,
  feeValue: estimate.feeValue,
};
const hash = await client.deployContract({ code, args: [], fees });
console.log("deploy tx:", hash);
const tx = await client.waitForTransactionReceipt({
  hash,
  interval: 5000,
  retries: 60,
});
console.log("status:", tx.status, tx.statusName ?? "");
console.log("recipient:", tx.recipient ?? tx.to ?? "");
console.log(
  "contractAddress:",
  tx.data?.contract_address ?? tx.contractAddress ?? ""
);
console.log("result:", JSON.stringify(tx.result ?? tx.txExecutionResult ?? ""));
