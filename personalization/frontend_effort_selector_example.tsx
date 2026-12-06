import React, { useState } from "react";

type EffortLevel = 1 | 2 | 3 | 4;

type Props = {
  onChange?: (level: EffortLevel) => void;
};

const OPTIONS: Array<{
  value: EffortLevel;
  label: string;
  description: string;
}> = [
  {
    value: 1,
    label: "여유 있음",
    description: "4회 이상 더 반복할 여유가 있었음",
  },
  {
    value: 2,
    label: "보통",
    description: "약 3회 정도 더 반복할 수 있었음",
  },
  {
    value: 3,
    label: "힘듦",
    description: "약 2회 정도 더 반복할 수 있었음",
  },
  {
    value: 4,
    label: "매우 힘듦",
    description: "1회 이하만 더 가능하거나 추가 반복이 어려웠음",
  },
];

export function EffortSelector({ onChange }: Props) {
  const [selected, setSelected] = useState<EffortLevel>(2);

  function selectLevel(level: EffortLevel) {
    setSelected(level);
    onChange?.(level);
  }

  return (
    <fieldset className="space-y-3">
      <legend className="font-semibold">이번 세트의 힘듦 정도를 선택해 주세요</legend>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {OPTIONS.map((option) => (
          <label
            key={option.value}
            className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3 ${
              selected === option.value
                ? "border-blue-600 bg-blue-50"
                : "border-gray-300 bg-white"
            }`}
          >
            <input
              type="radio"
              name="effort_level"
              value={option.value}
              checked={selected === option.value}
              onChange={() => selectLevel(option.value)}
              className="mt-1"
            />
            <span>
              <span className="block font-medium">{option.label}</span>
              <span className="block text-sm text-gray-600">
                {option.description}
              </span>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

// API request example:
// const payload = {
//   reps,
//   profile,
//   effort_level: selected, // 1, 2, 3, or 4
// };
// The backend maps effort_level to the existing RPE value before calling
// analyze_set(). Do not send the UI level as if it were an RPE 1-10 value.
