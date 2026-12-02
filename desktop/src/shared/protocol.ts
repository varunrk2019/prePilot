export type Speaker = "interviewer" | "user";
export type QuestionType =
  | "behavioral" | "technical" | "coding" | "system_design" | "small_talk" | "ai" | "java" | "database" | "lld";
export type AnswerStyle = "spoken" | "concise" | "star" | "natural" | "detailed";

export type ServerMessage =
  | { type: "transcript"; speaker: Speaker; text: string; is_final: boolean; speech_final: boolean }
  | { type: "question"; text: string; question_type: QuestionType }
  | { type: "answer_token"; question_id: number; text: string }
  | { type: "answer_done"; question_id: number }
  | { type: "answer_warning"; question_id: number; claims: string[]; note: string }
  | { type: "latency"; stage: string; ms: number }
  | { type: "error"; message: string };

export type ContextFrame = {
  type: "context";
  resume: string;
  job_description: string;
  role: string;
  company: string;
  style: AnswerStyle;
  language: string;
};

export type AnswerNowFrame = { type: "answer_now"; text: string };

export type HotkeyAction = "answer" | "screenshot" | "chat" | "clear" | "toggle" | "scroll_up" | "scroll_down";

export const HOTKEYS: Record<HotkeyAction, string> = {
  answer: "CommandOrControl+Shift+Enter",
  screenshot: "CommandOrControl+Shift+S",
  chat: "CommandOrControl+Shift+Space",
  clear: "CommandOrControl+Shift+Backspace",
  toggle: "CommandOrControl+Shift+H",
  scroll_up: "CommandOrControl+Shift+Up",
  scroll_down: "CommandOrControl+Shift+Down",
};
