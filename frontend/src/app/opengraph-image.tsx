import { ImageResponse } from "next/og";
import { profile } from "@/content/profile";

export const alt = `${profile.name} | ${profile.headline}`;
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpengraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          padding: 80,
          background: "#0b1020",
          color: "#e6ebf5",
        }}
      >
        <div style={{ fontSize: 28, color: "#8b9cff" }}>Resume</div>
        <div style={{ fontSize: 84, fontWeight: 700, marginTop: 12 }}>{profile.name}</div>
        <div style={{ fontSize: 48, color: "#8b9cff", marginTop: 8 }}>{profile.headline}</div>
        <div style={{ fontSize: 28, marginTop: 36, color: "#a3afc5" }}>
          12 years in software engineering · LLM, RAG and agent systems
        </div>
      </div>
    ),
    size,
  );
}
