
# PublicScorecardObservation

Explicit observation from a permitted source; not an authenticated feed.

## Properties

Name | Type
------------ | -------------
`matchId` | string
`sourceUrl` | string
`sourceType` | string
`observedAtUtc` | Date
`innings` | [Array&lt;PublicInningsScore&gt;](PublicInningsScore.md)

## Example

```typescript
import type { PublicScorecardObservation } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "sourceUrl": null,
  "sourceType": null,
  "observedAtUtc": null,
  "innings": null,
} satisfies PublicScorecardObservation

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as PublicScorecardObservation
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


