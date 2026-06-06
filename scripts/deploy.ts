import { ethers } from "hardhat";

async function main() {
  console.log("=========================================");
  console.log("Deploying MicroMarket contract to Monad...");
  console.log("=========================================");

  // Get the contract factory
  const MicroMarket = await ethers.getContractFactory("MicroMarket");

  // Deploy the contract
  const microMarket = await MicroMarket.deploy();

  // Wait for the deployment to finish
  await microMarket.waitForDeployment();

  const contractAddress = await microMarket.getAddress();

  console.log("-----------------------------------------");
  console.log(`[SUCCESS] MicroMarket deployed!`);
  console.log(`Contract Address: ${contractAddress}`);
  console.log("-----------------------------------------");
}

// Handle errors during deployment execution
main().catch((error) => {
  console.error("\n[ERROR] Deployment failed:");
  console.error(error);
  process.exitCode = 1;
});
