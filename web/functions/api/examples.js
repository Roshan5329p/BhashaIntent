import {
  SAMPLE_EXAMPLES,
  jsonResponse,
  optionsResponse,
} from "../_shared/bhasha.js";

export function onRequestOptions() {
  return optionsResponse();
}

export function onRequestGet() {
  return jsonResponse({ examples: SAMPLE_EXAMPLES });
}
