import type { QuestionType, ServerMessage, Speaker } from "../shared/protocol";

export type Line = { speaker: Speaker; text: string; final: boolean };
export type State = {
  lines: Line[];
  question: { text: string; type: QuestionType } | null;
  answers: Record<number, string>;
  warnings: Record<number, { claims: string[]; note: string }>;
  currentAnswer: number | null;
  answerDone: boolean;
  latency: Record<string, number>;
  error: string | null;
};

export const initialState: State = {
  lines: [],
  question: null,
  answers: {},
  warnings: {},
  currentAnswer: null,
  answerDone: true,
  latency: {},
  error: null,
};

export type Action = ServerMessage | { type: "clear" };

const MAX_LINES = 200;

export function reduce(state: State, msg: Action): State {
  switch (msg.type) {
    case "clear":
      return { ...initialState, latency: state.latency };
    case "transcript": {
      const lines = state.lines.slice();
      const last = lines[lines.length - 1];
      // An interim line from the same speaker is replaced by the next result.
      if (last && !last.final && last.speaker === msg.speaker) lines.pop();
      lines.push({ speaker: msg.speaker, text: msg.text, final: msg.is_final });
      return { ...state, lines: lines.slice(-MAX_LINES) };
    }
    case "question":
      return { ...state, question: { text: msg.text, type: msg.question_type }, error: null };
    case "answer_token": {
      // A new question id starts a fresh answer; older answers are kept for scrollback.
      const prev = state.answers[msg.question_id] ?? "";
      return {
        ...state,
        answers: { ...state.answers, [msg.question_id]: prev + msg.text },
        currentAnswer: msg.question_id,
        answerDone: false,
      };
    }
    case "answer_done":
      return msg.question_id === state.currentAnswer ? { ...state, answerDone: true } : state;
    case "answer_warning":
      return { ...state, warnings: { ...state.warnings, [msg.question_id]: { claims: msg.claims, note: msg.note } } };
    case "latency":
      return { ...state, latency: { ...state.latency, [msg.stage]: msg.ms } };
    case "error":
      return { ...state, error: msg.message };
    default:
      return state;
  }
}
