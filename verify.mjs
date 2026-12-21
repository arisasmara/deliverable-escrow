import { readFileSync } from "node:fs";
import { createClient, createAccount, generatePrivateKey } from "genlayer-js";
import { studionet } from "genlayer-js/chains";

const CONTRACT = "0x013Eb3011D99ffE4e33f063a8C558d2832BD04D5";
let key = readFileSync(
  process.env.HOME + "/.genlayer/agent-wallet.key",
  "utf8"
).trim();
if (!key.startsWith("0x")) key = "0x" + key;
const funder = createAccount(key);
const worker = createAccount(generatePrivateKey());
const client = createClient({ chain: studionet, account: funder });

async function fees() {
  const e = await client.estimateTransactionFees();
  return { distribution: e.distribution, feeValue: e.feeValue };
}
async function write(account, functionName, args, value = 0n) {
  const hash = await client.writeContract({
    account,
    address: CONTRACT,
    functionName,
    args,
    value,
    fees: await fees(),
  });
  const tx = await client.waitForTransactionReceipt({
    hash,
    interval: 5000,
    retries: 60,
  });
  console.log(functionName, "tx:", hash, "status:", tx.status);
  return tx;
}

console.log(
  "total_escrows:",
  await client.readContract({
    address: CONTRACT,
    functionName: "total_escrows",
    args: [],
  })
);

// fund the throwaway worker with a little test GEN for its claim tx
const fundHash = await client.transfer({
  to: worker.address,
  value: 50000000000000000n, // 0.05 GEN
});
console.log("worker funded:", worker.address, fundHash?.transactionHash ?? "");

await write(
  funder,
  "create_escrow",
  [
    worker.address,
    "Publish a public GitHub repository named pledgekeeper containing " +
      "a GenLayer Intelligent Contract for judging pledges.",
  ],
  1000000000000000n // 0.001 GEN
);
console.log(
  "escrow 1:",
  await client.readContract({
    address: CONTRACT,
    functionName: "get_escrow",
    args: ["1"],
  })
);
await write(worker, "submit_claim", [
  "1",
  "https://github.com/arisasmara/pledgekeeper",
  "The repository is public and contains the contract.",
]);
console.log(
  "escrow 1 after claim:",
  await client.readContract({
    address: CONTRACT,
    functionName: "get_escrow",
    args: ["1"],
  })
);
console.log(
  "worker balance:",
  (await client.getBalance({ address: worker.address })).toString()
);
