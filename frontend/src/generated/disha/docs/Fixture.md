
# Fixture

Explicit caller-supplied fixture. team_a is the batting-first XI.

## Properties

Name | Type
------------ | -------------
`matchId` | string
`matchDate` | Date
`gender` | string
`format` | string
`venue` | string
`source` | string
`xiConfirmed` | boolean
`battingFirstConfirmed` | boolean
`xiStatus` | string
`playingXi` | { [key: string]: Array&lt;string&gt;; }
`toss` | { [key: string]: string; }
`battingOrderLogits` | Array&lt;Array&lt;number&gt;&gt;
`bowlingWeights` | Array&lt;Array&lt;number&gt;&gt;
`teamA` | [Array&lt;Identity&gt;](Identity.md)
`teamB` | [Array&lt;Identity&gt;](Identity.md)
`bowlingAttackA` | Array&lt;string&gt;
`bowlingAttackB` | Array&lt;string&gt;

## Example

```typescript
import type { Fixture } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "matchDate": null,
  "gender": null,
  "format": null,
  "venue": null,
  "source": null,
  "xiConfirmed": null,
  "battingFirstConfirmed": null,
  "xiStatus": null,
  "playingXi": null,
  "toss": null,
  "battingOrderLogits": null,
  "bowlingWeights": null,
  "teamA": null,
  "teamB": null,
  "bowlingAttackA": null,
  "bowlingAttackB": null,
} satisfies Fixture

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as Fixture
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


