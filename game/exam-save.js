(() => {
  const key = "death_exam_s1e1_save_v4";
  const exam2Key = "death_exam_s1e2_save_v1";
  const s1BridgeKey = "DEATH_EXAM_S1_SAVE";

  function read() {
    try {
      const state = JSON.parse(localStorage.getItem(key));
      return typeof state?.stage === "string" && state.flags && state.npcs &&
        Array.isArray(state.history) && Array.isArray(state.clues) ? state : null;
    } catch {
      return null;
    }
  }

  function write(state) {
    try {
      localStorage.setItem(key, JSON.stringify(state));
      return true;
    } catch {
      return false;
    }
  }

  function readExam2() {
    try {
      const state = JSON.parse(localStorage.getItem(exam2Key));
      return typeof state?.stage === "string" && state.flags && state.npcs &&
        Array.isArray(state.history) ? state : null;
    } catch {
      return null;
    }
  }

  function writeExam2(state) {
    try {
      localStorage.setItem(exam2Key, JSON.stringify(state));
      return true;
    } catch {
      return false;
    }
  }

  function readBridge() {
    try {
      const data = JSON.parse(localStorage.getItem(s1BridgeKey));
      return data && data.exam1_cleared ? data : null;
    } catch {
      return null;
    }
  }

  window.WhiteMistSave = { key, read, write };
  window.BlackwaterSave = { key: exam2Key, read: readExam2, write: writeExam2, readBridge };
})();
