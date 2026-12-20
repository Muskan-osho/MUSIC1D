import { useEffect, useRef, useState } from "react";
import "./App.css";

const API_URL = "http://127.0.0.1:8000";

function App() {
  const audioRef = useRef(null);
  const lyricsContainerRef = useRef(null);

  const [lines, setLines] = useState([]);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);

  const [currentLineIndex, setCurrentLineIndex] = useState(-1);
  const [currentWordIndex, setCurrentWordIndex] = useState(-1);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [isPlaying, setIsPlaying] = useState(false);

  // ============================================================
  // LANGUAGE
  // false = Hindi
  // true  = Roman / English letters
  // ============================================================

  const [isEnglish, setIsEnglish] = useState(false);

  // ============================================================
  // GET DISPLAYED LYRIC TEXT (Roman)
  // ============================================================

  function getDisplayedText(line) {
    if (!line) return "";

    if (!isEnglish) {
      return line.text || "";
    }

    // 1. Prefer backend pre-calculated roman_text if available
    if (line.roman_text) {
      return line.roman_text;
    }

    // 2. Absolute fallback if missing
    return line.text || "";
  }

  // ============================================================
  // LOAD KARAOKE DATA
  // ============================================================

  useEffect(() => {
    async function loadKaraoke() {
      try {
        setLoading(true);
        setError("");

        const response = await fetch(
          `${API_URL}/api/karaoke`
        );

        if (!response.ok) {
          throw new Error(
            `Karaoke API returned ${response.status}`
          );
        }

        const data = await response.json();

        const normalizedLines = (data.lines || []).map(
          (line, lineIndex) => {
            const words = (line.words || []).map(
              (word, wordIndex) => ({
                ...word,
                wordIndex,
                start: Number(word.start),
                end: Number(word.end),
              })
            );

            return {
              ...line,
              lineIndex,
              line_number:
                line.line_number || lineIndex + 1,
              start: Number(line.start),
              end: Number(line.end),
              words,
            };
          }
        );

        setLines(normalizedLines);

        if (data.duration) {
          setDuration(Number(data.duration));
        }
      } catch (err) {
        console.error(
          "Karaoke loading error:",
          err
        );

        setError(
          "Unable to connect to Music1D AI service. Make sure FastAPI is running."
        );
      } finally {
        setLoading(false);
      }
    }

    loadKaraoke();
  }, []);

  // ============================================================
  // FIND CURRENT LYRIC + WORD
  // ============================================================

  function updateLyricPosition(time) {
    const safeTime = Number(time) || 0;

    setCurrentTime(safeTime);

    if (!lines.length) {
      setCurrentLineIndex(-1);
      setCurrentWordIndex(-1);
      return;
    }

    const lineIndex = lines.findIndex(
      (line) =>
        safeTime >= Number(line.start) &&
        safeTime < Number(line.end)
    );

    setCurrentLineIndex(lineIndex);

    if (lineIndex === -1) {
      setCurrentWordIndex(-1);
      return;
    }

    const activeLine = lines[lineIndex];

    const wordIndex = (
      activeLine.words || []
    ).findIndex(
      (word) =>
        safeTime >= Number(word.start) &&
        safeTime < Number(word.end)
    );

    setCurrentWordIndex(wordIndex);
  }

  // ============================================================
  // AUDIO EVENT SYNCHRONIZATION
  // ============================================================

  useEffect(() => {
    const audio = audioRef.current;

    if (!audio || !lines.length) {
      return;
    }

    const handleTimeUpdate = () => {
      updateLyricPosition(
        audio.currentTime
      );
    };

    const handleLoadedMetadata = () => {
      setDuration(audio.duration || 0);

      updateLyricPosition(
        audio.currentTime
      );
    };

    const handleDurationChange = () => {
      setDuration(audio.duration || 0);
    };

    const handlePlay = () => {
      setIsPlaying(true);

      updateLyricPosition(
        audio.currentTime
      );
    };

    const handlePlaying = () => {
      setIsPlaying(true);

      updateLyricPosition(
        audio.currentTime
      );
    };

    const handlePause = () => {
      setIsPlaying(false);

      updateLyricPosition(
        audio.currentTime
      );
    };

    const handleSeeking = () => {
      updateLyricPosition(
        audio.currentTime
      );
    };

    const handleSeeked = () => {
      updateLyricPosition(
        audio.currentTime
      );
    };

    const handleEnded = () => {
      setIsPlaying(false);

      updateLyricPosition(
        audio.currentTime
      );
    };

    const handleError = (event) => {
      console.error(
        "Audio error:",
        event
      );
    };

    audio.addEventListener(
      "timeupdate",
      handleTimeUpdate
    );

    audio.addEventListener(
      "loadedmetadata",
      handleLoadedMetadata
    );

    audio.addEventListener(
      "durationchange",
      handleDurationChange
    );

    audio.addEventListener(
      "play",
      handlePlay
    );

    audio.addEventListener(
      "playing",
      handlePlaying
    );

    audio.addEventListener(
      "pause",
      handlePause
    );

    audio.addEventListener(
      "seeking",
      handleSeeking
    );

    audio.addEventListener(
      "seeked",
      handleSeeked
    );

    audio.addEventListener(
      "ended",
      handleEnded
    );

    audio.addEventListener(
      "error",
      handleError
    );

    return () => {
      audio.removeEventListener(
        "timeupdate",
        handleTimeUpdate
      );

      audio.removeEventListener(
        "loadedmetadata",
        handleLoadedMetadata
      );

      audio.removeEventListener(
        "durationchange",
        handleDurationChange
      );

      audio.removeEventListener(
        "play",
        handlePlay
      );

      audio.removeEventListener(
        "playing",
        handlePlaying
      );

      audio.removeEventListener(
        "pause",
        handlePause
      );

      audio.removeEventListener(
        "seeking",
        handleSeeking
      );

      audio.removeEventListener(
        "seeked",
        handleSeeked
      );

      audio.removeEventListener(
        "ended",
        handleEnded
      );

      audio.removeEventListener(
        "error",
        handleError
      );
    };
  }, [lines]);

  // ============================================================
  // AUTOMATIC LYRIC SCROLL
  // ============================================================

  useEffect(() => {
    if (
      currentLineIndex < 0 ||
      !lyricsContainerRef.current
    ) {
      return;
    }

    const activeLine =
      lyricsContainerRef.current.querySelector(
        `[data-line-index="${currentLineIndex}"]`
      );

    if (!activeLine) {
      return;
    }

    activeLine.scrollIntoView({
      behavior: "smooth",
      block: "center",
    });
  }, [currentLineIndex]);

  // ============================================================
  // FORMAT TIME
  // ============================================================

  function formatTime(seconds) {
    const safeSeconds = Math.max(
      0,
      Number(seconds) || 0
    );

    const minutes = Math.floor(
      safeSeconds / 60
    );

    const secs = Math.floor(
      safeSeconds % 60
    );

    return (
      String(minutes).padStart(2, "0") +
      ":" +
      String(secs).padStart(2, "0")
    );
  }

  // ============================================================
  // PLAY / PAUSE
  // ============================================================

  async function togglePlay() {
    const audio = audioRef.current;

    if (!audio) {
      return;
    }

    try {
      if (audio.paused) {
        await audio.play();
      } else {
        audio.pause();
      }
    } catch (err) {
      console.error(
        "Play error:",
        err
      );
    }
  }

  // ============================================================
  // SEEK
  // ============================================================

  function seekTo(time) {
    const audio = audioRef.current;

    if (!audio) {
      return;
    }

    const safeDuration =
      Number(audio.duration) ||
      Number(duration) ||
      0;

    const safeTime = Math.max(
      0,
      Math.min(
        Number(time) || 0,
        safeDuration
      )
    );

    audio.currentTime = safeTime;

    updateLyricPosition(safeTime);
  }

  // ============================================================
  // SKIP
  // ============================================================

  function skip(seconds) {
    const audio = audioRef.current;

    if (!audio) {
      return;
    }

    seekTo(
      Number(audio.currentTime) + seconds
    );
  }

  // ============================================================
  // PROGRESS BAR
  // ============================================================

  function handleProgressChange(event) {
    const value = Number(
      event.target.value
    );

    seekTo(value);
  }

  // ============================================================
  // CLICK LYRIC TO SEEK
  // ============================================================

  function handleLyricClick(line) {
    seekTo(Number(line.start));
  }

  // ============================================================
  // LOADING SCREEN
  // ============================================================

  if (loading) {
    return (
      <div className="app">
        <div className="loading-screen">
          <div className="loading-title">
            Music1D
          </div>
          <div className="loading-text">
            Loading lyrics...
          </div>
        </div>
      </div>
    );
  }

  // ============================================================
  // ERROR SCREEN
  // ============================================================

  if (error) {
    return (
      <div className="app">
        <div className="error-screen">
          <h1>
            Music1D AI Service
          </h1>
          <p>{error}</p>
          <p className="error-url">
            {API_URL}
          </p>
        </div>
      </div>
    );
  }

  // ============================================================
  // MAIN UI
  // ============================================================

  return (
    <div className="app">

      {/* HEADER */}
      <header className="app-header">
        <div className="brand">
          <div className="brand-icon">
            🎵
          </div>
          <div>
            <h1>
              Music1D
            </h1>
            <p>
              AI Music Learning
            </p>
          </div>
        </div>
      </header>

      {/* SONG INFORMATION */}
      <section className="song-info">
        <div className="song-cover">
          🎧
        </div>
        <div className="song-details">
          <h2>
            Tere Bina
          </h2>
          <p>
            A. R. Rahman
          </p>
          <span>
            Guru
          </span>
        </div>
      </section>

      {/* LANGUAGE BUTTONS */}
      <div className="language-switcher">
        <button
          type="button"
          className={
            "language-button " +
            (!isEnglish
              ? "active"
              : "")
          }
          onClick={() =>
            setIsEnglish(false)
          }
        >
          <span className="language-symbol">
            अ
          </span>
          Hindi
        </button>

        <button
          type="button"
          className={
            "language-button " +
            (isEnglish
              ? "active"
              : "")
          }
          onClick={() =>
            setIsEnglish(true)
          }
        >
          <span className="language-symbol">
            A
          </span>
          Roman
        </button>
      </div>

      {/* LYRICS */}
      <main
        className="lyrics-container"
        ref={lyricsContainerRef}
      >
        <div className="lyrics-top-space" />

        {lines.map(
          (line, lineIndex) => {
            const isCurrentLine =
              lineIndex ===
              currentLineIndex;

            return (
              <div
                key={
                  `${lineIndex}-${line.line_number}`
                }
                data-line-index={
                  lineIndex
                }
                className={
                  "lyric-line " +
                  (
                    isCurrentLine
                      ? "current-line"
                      : ""
                  )
                }
                onClick={() =>
                  handleLyricClick(line)
                }
              >
                {isEnglish ? (
                  <span className="translated-line">
                    {getDisplayedText(line)}
                  </span>
                ) : (
                  line.words && line.words.length > 0 ? (
                    line.words.map(
                      (
                        word,
                        wordIndex
                      ) => {
                        const active =
                          isCurrentLine &&
                          wordIndex ===
                            currentWordIndex;

                        return (
                          <span
                            key={
                              `${lineIndex}-${wordIndex}`
                            }
                            className={
                              "lyric-word " +
                              (
                                active
                                  ? "active-word"
                                  : ""
                              )
                            }
                          >
                            {word.word}

                            {wordIndex <
                              line.words.length - 1
                              ? "\u00A0"
                              : ""}
                          </span>
                        );
                      }
                    )
                  ) : (
                    <span className="translated-line">
                      {line.text || ""}
                    </span>
                  )
                )}
              </div>
            );
          }
        )}

        <div className="lyrics-bottom-space" />
      </main>

      {/* PLAYER */}
      <section className="player">
        <audio
          ref={audioRef}
          src={`${API_URL}/api/audio`}
          preload="metadata"
        />

        {/* PROGRESS */}
        <div className="progress-area">
          <span className="time">
            {formatTime(currentTime)}
          </span>

          <input
            className="progress-slider"
            type="range"
            min="0"
            max={duration || 0}
            step="0.01"
            value={
              Math.min(
                currentTime,
                duration || currentTime
              )
            }
            onChange={
              handleProgressChange
            }
          />

          <span className="time">
            {formatTime(duration)}
          </span>
        </div>

        {/* CONTROLS */}
        <div className="player-controls">
          <button
            className="control-button"
            onClick={() =>
              skip(-10)
            }
            title="Back 10 seconds"
          >
            ↶
            <span>
              10
            </span>
          </button>

          <button
            className="play-button"
            onClick={
              togglePlay
            }
            aria-label={
              isPlaying
                ? "Pause"
                : "Play"
            }
          >
            {isPlaying
              ? "❚❚"
              : "▶"}
          </button>

          <button
            className="control-button"
            onClick={() =>
              skip(10)
            }
            title="Forward 10 seconds"
          >
            ↷
            <span>
              10
            </span>
          </button>
        </div>
      </section>

    </div>
  );
}

export default App;