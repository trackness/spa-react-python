import { createFileRoute } from "@tanstack/react-router";
import { projectName } from "@/project";

export const Route = createFileRoute("/")({ component: HomePage });

function HomePage() {
  return <h1>{projectName}</h1>;
}
