import { runHostSuite } from "../test-host-large/runLargeHostTests";

void runHostSuite(true).catch(err => {
  console.error("VS Code host tests failed:", err);
  process.exitCode = 1;
});
