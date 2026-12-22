
# RegisteredFixture

User-registered WBBL match identity and official fantasy cutoff.  A registration is not evidence of a fixture, playing XI or toss.

## Properties

Name | Type
------------ | -------------
`matchId` | string
`competition` | string
`teamA` | string
`teamB` | string
`scheduledStartUtc` | Date
`fantasyLockUtc` | Date
`venue` | string
`latitude` | number
`longitude` | number

## Example

```typescript
import type { RegisteredFixture } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "competition": null,
  "teamA": null,
  "teamB": null,
  "scheduledStartUtc": null,
  "fantasyLockUtc": null,
  "venue": null,
  "latitude": null,
  "longitude": null,
} satisfies RegisteredFixture

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as RegisteredFixture
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


