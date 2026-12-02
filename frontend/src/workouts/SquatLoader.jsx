function Head({ transform }) {
  return (
    <g transform={transform}>
      <path d="M51 41 L51 36 C47 35 45 33 45 30 L45 28 L42 27 C41 27 40 25 42 23 L44 21 C44 13 48 8 54 6 C61 4 68 7 71 13 C74 18 74 24 71 28 C69 31 66 34 63 35 L62 41" />
      <path d="M68 21 C71 18 73 21 71 25 L69 27" />
    </g>
  )
}

export default function SquatLoader() {
  return (
    <svg className="squat-loader" viewBox="0 0 114 136" aria-hidden="true" focusable="false"
      fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
      <g className="squat-loader__pose squat-loader__pose--standing">
        <Head />
        <path d="M51 41 C49 43 42 43 39 47 C35 51 32 58 34 62 C36 67 42 68 48 64 L51 62" />
        <path d="M40 56 C38 60 40 61 43 60 L51 55" />
        <path d="M62 41 C66 42 74 43 78 48 C82 53 85 61 81 65 C78 70 72 72 66 70 L54 66 C51 65 49 63 50 60 L51 56 C52 53 54 52 56 54 L59 56 L68 60 L72 53" />
        <path d="M54 55 L57 59" />
        <path d="M43 67 C43 74 40 77 39 85 C38 92 39 98 40 104 L39 112 C38 115 35 116 32 118 C30 120 31 122 34 122 H45 C48 122 49 120 48 117 L49 111 L52 96 L57 86" />
        <path d="M57 86 C58 94 60 102 62 109 L62 117 C62 120 59 121 56 123 C54 125 56 128 59 128 L73 127 C76 127 78 125 77 123 L74 118 L75 106 L76 92 C79 84 76 76 73 70" />
      </g>

      <g className="squat-loader__pose squat-loader__pose--half">
        <Head transform="translate(-4 11) rotate(-8 58 25)" />
        <path d="M49 53 C45 54 39 54 36 58 C32 62 29 68 31 72 C33 77 39 77 44 73 L47 71" />
        <path d="M37 66 C35 69 37 71 40 69 L47 64" />
        <path d="M60 51 C65 52 72 54 75 58 C79 63 80 69 76 74 C72 79 66 80 61 78 L49 75 C46 74 44 71 45 68 L46 64 C47 62 49 61 51 63 L54 65 L64 68 L69 62" />
        <path d="M49 64 L52 68" />
        <path d="M40 76 C42 80 40 83 35 87 C31 92 32 97 37 102 L39 112 C38 115 35 116 32 118 C30 120 31 122 34 122 H45 C48 122 49 120 48 117 L47 110 L49 103 L57 95" />
        <path d="M57 95 C57 101 60 109 62 117 C62 120 59 121 56 123 C54 125 56 128 59 128 L73 127 C76 127 78 125 77 123 L74 118 L71 108 L68 100 C76 97 83 92 83 87 C83 82 78 77 76 74" />
      </g>

      <g className="squat-loader__pose squat-loader__pose--bottom">
        <Head transform="translate(-10 24) rotate(-15 58 25)" />
        <path d="M45 66 C41 66 36 66 32 69 C28 73 25 79 27 83 C29 87 35 88 39 84 L44 81" />
        <path d="M33 77 C31 80 33 82 36 80 L44 74" />
        <path d="M56 63 C61 64 67 66 71 70 C75 75 75 81 70 85 C65 89 59 89 54 87 L46 85 C42 84 41 81 42 78 L43 74 C44 72 46 71 48 73 L51 75 L60 78 L65 73" />
        <path d="M46 74 L49 78" />
        <path d="M36 86 C29 90 31 96 36 102 L39 112 C38 115 35 116 32 118 C30 120 31 122 34 122 H45 C48 122 49 120 48 117 L46 108 C46 104 50 102 55 100" />
        <path d="M55 100 C56 105 60 111 62 117 C62 120 59 121 56 123 C54 125 56 128 59 128 L73 127 C76 127 78 125 77 123 L74 118 L71 109 L67 103 C74 106 82 106 86 102 C90 98 87 93 82 89 L73 82" />
      </g>
    </svg>
  )
}
