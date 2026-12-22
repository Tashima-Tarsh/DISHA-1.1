
# MatchupRecord


## Properties

Name | Type
------------ | -------------
`batter` | string
`bowler` | string
`balls` | number
`runs` | number
`dismissals` | number
`dots` | number
`fours` | number
`sixes` | number
`bowlingStyle` | string

## Example

```typescript
import type { MatchupRecord } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "batter": null,
  "bowler": null,
  "balls": null,
  "runs": null,
  "dismissals": null,
  "dots": null,
  "fours": null,
  "sixes": null,
  "bowlingStyle": null,
} satisfies MatchupRecord

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as MatchupRecord
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


