<script setup lang="ts">
defineProps<{ signal: string }>();
</script>

<template>
  <div class="double-art" aria-hidden="true">
    <svg viewBox="0 0 450 300" fill="none">
      <ellipse cx="229" cy="146" rx="175" ry="125" fill="#e8effe" />
      <path
        class="connection-thread"
        d="M42 157C30 56 153 12 256 38S424 127 399 227"
        stroke="#b6cbee"
        stroke-width="1.5"
        stroke-dasharray="5 9"
      />
      <g class="little-double little-one">
        <rect
          x="27"
          y="49"
          width="33"
          height="42"
          rx="16"
          fill="#fff"
          stroke="#b7ccef"
        />
        <path
          d="M37 64v3m11-3v3m-11 8q5 5 10 0"
          stroke="#7294cf"
          stroke-width="2"
          stroke-linecap="round"
        />
      </g>
      <g class="little-double little-two">
        <rect
          x="372"
          y="48"
          width="34"
          height="43"
          rx="16"
          fill="#fff3c9"
          stroke="#ecd27d"
        />
        <path
          d="M382 62v3m11-3v3m-11 8q5 5 10 0"
          stroke="#9b8241"
          stroke-width="2"
          stroke-linecap="round"
        />
      </g>
      <g class="little-double little-three">
        <rect x="380" y="213" width="30" height="38" rx="15" fill="#ffe3ce" />
        <path
          d="M388 226v3m10-3v3m-10 7q5 4 10 0"
          stroke="#a97453"
          stroke-width="2"
          stroke-linecap="round"
        />
      </g>
      <ellipse
        class="duo-shadow"
        cx="224"
        cy="254"
        rx="134"
        ry="10"
        fill="#d5e0f6"
      />
      <g :key="signal" class="duo-reaction">
        <g class="art-primary">
          <rect
            x="83"
            y="70"
            width="153"
            height="169"
            rx="72"
            transform="rotate(-9 83 70)"
            fill="#2e63cf"
            stroke="#253755"
            stroke-width="1.6"
          />
          <g class="face-gaze">
            <g class="blink-eyes primary-eyes">
              <path
                d="M125 131V142M173 123V134"
                stroke="white"
                stroke-width="8"
                stroke-linecap="round"
              />
            </g>
            <path
              class="duo-smile"
              d="M134 165Q157 186 181 156"
              stroke="white"
              stroke-width="5"
              stroke-linecap="round"
            />
          </g>
          <circle cx="115" cy="157" r="6" fill="#e9a485" />
          <circle cx="191" cy="145" r="6" fill="#e9a485" />
          <path
            class="hello-hand"
            d="M95 167Q55 147 69 113m-1 0-5-9m5 9 2-12m-2 12 10-7"
            stroke="#2e63cf"
            stroke-width="7"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </g>
        <g class="art-secondary">
          <rect
            x="222"
            y="78"
            width="148"
            height="163"
            rx="70"
            transform="rotate(11 222 78)"
            fill="#f5d774"
            stroke="#253755"
            stroke-width="1.6"
          />
          <g class="face-gaze">
            <g class="blink-eyes secondary-eyes">
              <path
                d="M247 145V155M296 154V164"
                stroke="#253755"
                stroke-width="7"
                stroke-linecap="round"
              />
            </g>
            <path
              class="duo-smile"
              d="M246 179Q263 204 290 188"
              stroke="#253755"
              stroke-width="4"
              stroke-linecap="round"
            />
          </g>
          <circle cx="236" cy="171" r="5" fill="#edae82" />
          <circle cx="309" cy="183" r="5" fill="#edae82" />
        </g>
      </g>
      <circle cx="53" cy="225" r="7" fill="#f5d774" />
      <path
        d="m347 33 12-10M365 33l13-3"
        stroke="#8eace3"
        stroke-width="3"
        stroke-linecap="round"
      />
    </svg>
    <span class="art-label label-you">vous</span>
    <span class="art-label label-double">un air de famille.</span>
    <span class="scene-hint">Passez leur dire bonjour.</span>
  </div>
</template>
