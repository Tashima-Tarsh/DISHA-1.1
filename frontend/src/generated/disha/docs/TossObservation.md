
# TossObservation


## Properties

Name | Type
------------ | -------------
`matchId` | string
`sourceUrl` | string
`sourceType` | string
`observedAtUtc` | Date
`tossWinner` | string
`tossDecision` | string
`pitchReportText` | string

## Example

```typescript
import type { TossObservation } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "sourceUrl": null,
  "sourceType": null,
  "observedAtUtc": null,
  "tossWinner": null,
  "tossDecision": null,
  "pitchReportText": null,
} satisfies TossObservation

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as TossObservation
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


