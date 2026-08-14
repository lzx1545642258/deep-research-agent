import { create } from "zustand";

interface UiState {
  /** 输入栏草稿文本（欢迎页卡片点击时填入） */
  inputDraft: string;
  setInputDraft: (text: string) => void;
}

export const useUiStore = create<UiState>((set) => ({
  inputDraft: "",
  setInputDraft: (text) => set({ inputDraft: text }),
}));
