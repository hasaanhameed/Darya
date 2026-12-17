"use client";

import { PauseIcon, PlayIcon } from "@phosphor-icons/react";
import { useIsFetching } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import type { Timeline } from "@/lib/api/types";
import { addDays, daysBetween, formatDay } from "@/lib/format/time";

// How long Play takes per day. Loading happens inside this time, so the pace stays even unless loading takes longer.
const PLAY_STEP_MS = 600;

interface TimeSliderProps {
  timeline: Timeline;
  day: string;
  onChange: (day: string) => void;
}

/** Picks the day the whole dashboard shows. Play steps through the days, waiting for each one to load. */
export function TimeSlider({ timeline, day, onChange }: TimeSliderProps) {
  const [playing, setPlaying] = useState(false);
  const [dayWithTimeUp, setDayWithTimeUp] = useState<string | null>(null);
  const isLastDay = day >= timeline.last_day;
  const isLoading = useIsFetching() > 0;

  useEffect(() => {
    if (!playing) return;
    const timer = setTimeout(() => {
      if (isLastDay) setPlaying(false);
      else setDayWithTimeUp(day);
    }, PLAY_STEP_MS);
    return () => clearTimeout(timer);
  }, [playing, isLastDay, day]);

  useEffect(() => {
    // Without waiting for the data, a slow API would leave the map on an old day while the slider runs ahead.
    if (playing && dayWithTimeUp === day && !isLoading) onChange(addDays(day, 1));
  }, [playing, dayWithTimeUp, isLoading, day, onChange]);

  function togglePlay() {
    if (!playing && isLastDay) onChange(timeline.first_day); // play again from the start
    setDayWithTimeUp(null);
    setPlaying(!playing);
  }

  function pickDay(dayIndex: number) {
    setPlaying(false);
    onChange(addDays(timeline.first_day, dayIndex));
  }

  return (
    <section aria-label="Day shown" className="flex shrink-0 items-center gap-4 border-t border-rule bg-shallows px-4 py-2">
      <button
        type="button"
        onClick={togglePlay}
        aria-label={playing ? "Pause" : "Play day by day"}
        className="rounded-control bg-deep p-2 text-deep-ink hover:bg-ink"
      >
        {playing ? <PauseIcon size={16} weight="fill" /> : <PlayIcon size={16} weight="fill" />}
      </button>

      <div className="w-24 shrink-0">
        <p className="text-title font-semibold tabular-nums">{formatDay(day)}</p>
        <p className="text-meta text-ink-2">{day.slice(0, 4)} replay</p>
      </div>

      <div className="min-w-0 flex-1">
        <input
          type="range"
          min={0}
          max={daysBetween(timeline.first_day, timeline.last_day)}
          value={daysBetween(timeline.first_day, day)}
          onChange={(event) => pickDay(Number(event.target.value))}
          aria-label="Day shown"
          aria-valuetext={formatDay(day)}
          className="block w-full accent-channel"
        />
        <div className="flex justify-between text-meta text-ink-3 tabular-nums">
          <span>
            {formatDay(timeline.first_day)} {timeline.first_day.slice(0, 4)}
          </span>
          <span>
            {formatDay(timeline.last_day)} {timeline.last_day.slice(0, 4)}
          </span>
        </div>
      </div>
    </section>
  );
}
